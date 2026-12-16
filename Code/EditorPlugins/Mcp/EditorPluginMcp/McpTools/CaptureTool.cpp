#include <EditorPluginMcp/EditorPluginMcpPCH.h>

#include <EditorPluginMcp/McpDocument.h>
#include <EditorPluginMcp/McpTools/CaptureTool.h>
#include <EditorFramework/DocumentWindow/EngineDocumentWindow.moc.h>
#include <EditorFramework/DocumentWindow/EngineViewWidget.moc.h>
#include <GuiFoundation/ContainerWindow/ContainerWindow.moc.h>
#include <Mcp/McpJson.h>
#include <Mcp/McpJsonWriter.h>

#include <QDir>
#include <QFileInfo>
#include <QImage>
#include <QPainter>
#include <QFile>
#include <QUuid>

EZ_BEGIN_DYNAMIC_REFLECTED_TYPE(ezMcpCaptureTool, 1, ezRTTIDefaultAllocator<ezMcpCaptureTool>)
EZ_END_DYNAMIC_REFLECTED_TYPE;

void ezMcpCaptureTool::GetSupportedTools(ezDynamicArray<ezMcpToolDesc>& out_tools) const
{
  auto& editor = out_tools.ExpandAndGetRef();
  editor.m_sName = "editor_screenshot";
  editor.m_sDescription = "Capture the visible editor window as a temporary PNG. For an unobstructed GPU image use render_capture.";

  auto& view = out_tools.ExpandAndGetRef();
  view.m_sName = "render_capture";
  view.m_sDescription = "Capture the next rendered frame of an open visible document. View is a zero-based viewport index.";
  view.m_sInputSchema = R"({"type":"object","properties":{"document":{"type":"string"},"view":{"type":"integer","minimum":0}},"required":["document"]})";
}

void ezMcpCaptureTool::Execute(ezStringView sToolName, const ezVariantDictionary& arguments, ezMcpToolResult& out_result)
{
  if (m_sPending.IsEmpty())
  {
    const QString path = QDir::temp().filePath("ez-" + QUuid::createUuid().toString(QUuid::WithoutBraces) + ".png");
    if (sToolName == "editor_screenshot")
    {
      auto* window = ezQtContainerWindow::GetContainerWindow();
      if (!window || !window->isVisible() || window->isMinimized())
        return out_result.SetError("Show the editor window before capturing it.");

      // Wayland compositors may return black for screen grabs. Paint only our
      // widgets and read back the embedded Vulkan surfaces from the engine.
      m_Editor = window->grab().toImage();
      for (auto* view : window->findChildren<ezQtEngineViewWidget*>())
      {
        if (!view->isVisible() || view->window() != window)
          continue;
        const QString part = path + QString::number(m_Views.size()) + ".png";
        m_Views.append({part, QRect(view->mapTo(window, QPoint()), view->size())});
        view->TakeScreenshot(part.toUtf8().constData());
      }
    }
    else
    {
      const auto id = ezMcpJson::GetString(arguments, "document");
      auto* doc = ezMcpDocument::Find(id);
      if (!doc)
        return ezMcpDocument::SetNotOpenError(out_result, id);

      auto* window = qobject_cast<ezQtEngineDocumentWindow*>(ezQtDocumentWindow::FindWindowByDocument(doc));
      const auto index = ezMcpJson::GetInt(arguments, "view", 0);
      if (!window || index < 0 || index >= window->GetViewWidgets().GetCount() || !window->GetViewWidgets()[index]->isVisible())
        return out_result.SetError("Open and show the requested document viewport first.");

      window->GetViewWidgets()[index]->TakeScreenshot(path.toUtf8().constData());
    }
    m_sPending = path.toUtf8().constData();
    m_Deadline = ezTime::Now() + ezTime::MakeFromSeconds(20);
  }

  // The engine writes asynchronously. Wait for a complete PNG before returning its path.
  const QString path = QString::fromUtf8(m_sPending.GetData());
  if (ezTime::Now() >= m_Deadline)
  {
    for (const auto& part : m_Views)
      QFile::remove(part.first);
    m_Views.clear();
    m_Editor = {};
    m_sPending.Clear();
    return out_result.SetError("Timed out waiting for the engine to render the viewport.");
  }

  while (!m_Views.isEmpty())
  {
    const auto& part = m_Views.last();
    const QImage frame(part.first);
    if (frame.isNull())
    {
      out_result.m_bNotFinished = true;
      return;
    }
    QPainter(&m_Editor).drawImage(part.second, frame);
    QFile::remove(part.first);
    m_Views.removeLast();
  }

  if (!m_Editor.isNull())
  {
    const bool saved = m_Editor.save(path);
    m_Editor = {};
    if (!saved)
    {
      m_sPending.Clear();
      return out_result.SetError("Cannot save the editor capture.");
    }
  }

  const QImage image(path);
  if (image.isNull())
  {
    out_result.m_bNotFinished = true;
    return;
  }

  ezMcpJsonWriter writer;
  writer.BeginObject();
  writer.AddVariableString("path", m_sPending);
  writer.AddVariableUInt32("width", image.width());
  writer.AddVariableUInt32("height", image.height());
  writer.EndObject();
  out_result.m_sText = writer.GetResult();
  m_sPending.Clear();
}
