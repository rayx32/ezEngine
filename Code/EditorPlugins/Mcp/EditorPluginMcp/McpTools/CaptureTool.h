#pragma once

#include <Mcp/McpTool.h>
#include <Foundation/Time/Time.h>
#include <QImage>
#include <QList>

class ezMcpCaptureTool : public ezMcpToolProvider
{
  EZ_ADD_DYNAMIC_REFLECTION(ezMcpCaptureTool, ezMcpToolProvider);

public:
  void GetSupportedTools(ezDynamicArray<ezMcpToolDesc>& out_tools) const override;
  void Execute(ezStringView sToolName, const ezVariantDictionary& arguments, ezMcpToolResult& out_result) override;

private:
  ezStringBuilder m_sPending;
  ezTime m_Deadline;
  QImage m_Editor;
  QList<QPair<QString, QRect>> m_Views;
};
