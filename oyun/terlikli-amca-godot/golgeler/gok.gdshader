// Gökyüzü: ekranda yukarıdan aşağı mavi → açık mavi → krem
shader_type sky;
void sky() {
	float y = SCREEN_UV.y;
	vec3 a = vec3(0.486, 0.776, 0.933);
	vec3 b = vec3(0.812, 0.933, 0.980);
	vec3 c = vec3(1.0, 0.945, 0.812);
	vec3 s = y < 0.6 ? mix(a, b, y / 0.6) : mix(b, c, (y - 0.6) / 0.4);
	COLOR = pow(s, vec3(2.2));
}
