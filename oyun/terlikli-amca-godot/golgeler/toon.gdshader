// Çizgi roman toon gölgesi: 3 keskin ton (gölge / orta / aydınlık), gölgede yarım ton noktaları.
// Renk köşe renginden gelir (doğrusal). Köşe alfası < 0.75 = ten: "kizar" ile kızarır.
shader_type spatial;
render_mode cull_back, specular_disabled;

uniform float kizar = 0.0;
uniform bool yarim_ton = true;
uniform vec4 carpan : source_color = vec4(1.0);

void fragment() {
	vec3 c = COLOR.rgb * carpan.rgb;
	float ten = step(COLOR.a, 0.75);
	c = mix(c, vec3(0.80, 0.19, 0.10), kizar * ten);
	ALBEDO = c;
}

void light() {
	float nl = max(dot(NORMAL, LIGHT), 0.0) * ATTENUATION;
	float band = nl > 0.42 ? 0.5 : (nl > 0.1 ? 0.25 : 0.0);
	if (band < 0.01 && yarim_ton) {
		float px = max(1.0, VIEWPORT_SIZE.y / 844.0);
		vec2 g = mat2(vec2(0.7071, 0.7071), vec2(-0.7071, 0.7071)) * (FRAGCOORD.xy / (6.0 * px));
		float d = length(fract(g) - 0.5);
		band -= 0.09 * (1.0 - smoothstep(0.2, 0.25, d));
	}
	DIFFUSE_LIGHT += vec3(1.0, 0.93, 0.82) * band;
}
