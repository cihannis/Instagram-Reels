// Mürekkep konturu: ters kabuk, ekran uzayında sabit kalınlık (844 px yüksekliğe göre "kalinlik" piksel).
// Yön olarak TANGENT içine yazılmış yumuşatılmış normal kullanılır (köşelerde çizgi kopmaz).
shader_type spatial;
render_mode unshaded, cull_front, shadows_disabled, fog_disabled;

uniform float kalinlik = 3.0;
uniform vec4 renk : source_color = vec4(0.078, 0.063, 0.078, 1.0);

void vertex() {
	vec4 clip = PROJECTION_MATRIX * (MODELVIEW_MATRIX * vec4(VERTEX, 1.0));
	vec3 nv = normalize(mat3(MODELVIEW_MATRIX) * TANGENT);
	vec2 d = (PROJECTION_MATRIX * vec4(nv, 0.0)).xy * VIEWPORT_SIZE;
	float l = length(d);
	d = l > 1e-6 ? d / l : vec2(0.0);
	float s = VIEWPORT_SIZE.y / 844.0;
	clip.xy += d * (2.0 * kalinlik * s) / VIEWPORT_SIZE * clip.w;
	POSITION = clip;
}

void fragment() {
	ALBEDO = renk.rgb;
}
