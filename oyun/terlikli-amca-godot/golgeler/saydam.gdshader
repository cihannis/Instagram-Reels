// Işıksız saydam (uyarı çerçevesi, temas gölgesi, su halkası, parçacık)
shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled, fog_disabled, depth_draw_never;
uniform vec4 renk : source_color = vec4(1.0);
uniform float opaklik = 1.0;
void fragment() {
	ALBEDO = COLOR.rgb * renk.rgb;
	ALPHA = opaklik * renk.a;
}
