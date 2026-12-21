// Berber direği: dönen kırmızı-beyaz sarmal şerit, toon ışıklı
shader_type spatial;
render_mode cull_back, specular_disabled;
varying vec3 yerel;
void vertex() { yerel = VERTEX; }
void fragment() {
	float a = atan(yerel.z, yerel.x) / 6.2831853;
	float s = fract(yerel.y * 2.2 + a - TIME * 0.5);
	ALBEDO = s < 0.45 ? vec3(0.672, 0.019, 0.019) : vec3(1.0);
}
void light() {
	float nl = max(dot(NORMAL, LIGHT), 0.0) * ATTENUATION;
	DIFFUSE_LIGHT += vec3(1.0, 0.93, 0.82) * (nl > 0.42 ? 0.5 : (nl > 0.1 ? 0.25 : 0.0));
}
