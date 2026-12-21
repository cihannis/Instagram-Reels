// Işıksız düz renk (uzak siluet, bulut)
shader_type spatial;
render_mode unshaded, cull_back, shadows_disabled, fog_disabled;
uniform vec4 carpan : source_color = vec4(1.0);
void fragment() {
	ALBEDO = COLOR.rgb * carpan.rgb;
}
