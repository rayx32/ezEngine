#pragma once

#include <Shaders/Common/Common.h>

struct ezMaterialData
{
#if defined(USE_LEGACY_LIGHTING)
  float legacyExponent;
#  if defined(USE_VERTEX_LIGHTING)
  float3 vertexDiffuse;
  float3 vertexSpecular;
#  endif
#endif
  float3 worldPosition;
  float3 worldNormal;
  float3 vertexNormal;

  float3 diffuseColor;
  float3 specularColor;
  float3 emissiveColor;
  float4 refractionColor;
  float roughness;
  float perceptualRoughness;
  float occlusion;
  float opacity;

  float3 subsurfaceColor;
  float subsurfaceScatterPower;
  float subsurfaceShadowFalloff;
};
