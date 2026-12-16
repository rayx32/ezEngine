#pragma once

// The common light loop supplies radiance, visibility and the final 1/pi.
AccumulatedLight LegacyShading(ezMaterialData mat, float3 L, float3 specL, float3 V)
{
  float3 N = mat.worldNormal;
  float nl = saturate(dot(N, L));
  float diffuse = nl;
#if LEGACY_MODEL == LEGACY_MODEL_OREN_NAYAR
  // Oren-Nayar's qualitative model, sigma in radians. The projected dot
  // product includes both sines, so no azimuth normalization is needed.
  float sigma = GetMaterialData(DiffuseRoughness) * (0.5 * PI);
  float s2 = sigma * sigma;
  float A = 1.0 - 0.5 * s2 / (s2 + 0.33);
  float B = 0.45 * s2 / (s2 + 0.09);
  float nv = saturate(dot(N, V));
  float projected = max(0.0, dot(L, V) - nl * nv);
  diffuse *= A + B * projected / max(max(nl, nv), 1e-5);
#endif
  float rv = saturate(dot(reflect(-specL, N), V));
  float spec = dot(N, specL) > 0.0 ? pow(rv, mat.legacyExponent) : 0.0;
  return InitializeLight(mat.diffuseColor * diffuse, mat.specularColor * spec * PI);
}
