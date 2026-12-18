
relieve("GL_Cuerpo", REL_CUERPO, m_cuerpo, 4, AJ_CUERPO, False, COSTURA_CUELLO)
# Botas aparte: forma del perfil (puntera, empeine, talón) y ancho del frente
relieve("GL_Pie_D", REL_PIE_D, m_cabeza, 4, AJ_PIE_D, True)
relieve("GL_Pie_I", REL_PIE_I, m_cabeza, 4, AJ_PIE_I, True)
relieve("GL_Cabeza", REL_CABEZA, m_cabeza, 4, AJ_CABEZA, False, COSTURA_CUELLO)
# Brazos aparte (solapados 12 px con el tronco): al animar cada uno solo sigue a sus huesos
relieve("GL_Brazo_I", REL_BRAZO_I, m_brazos, 4, AJ_BRAZO_I)
relieve("GL_Brazo_D", REL_BRAZO_D, m_brazos, 4, AJ_BRAZO_D)
# Cuello: tubo por dentro, de la cabeza a la gola, para que no quede hueco al moverse
tubo("GL_Cuello", [[0.0, -0.045, z_de(140)], [0.0, -0.035, z_de(168)], [0.0, -0.02, z_de(205)]],
     [0.045, 0.048, 0.055], m_cuerpo, n=10)
# Manos abiertas, como en el dibujo (con "Brazo" en el nombre: siguen al brazo separado)
ejd = ejes_mano(MANO_D[0], MANO_D[1], -1)
eji = ejes_mano(MANO_I[0], MANO_I[1], 1)
mano_abierta("GL_Brazo_D_Mano", MANO_D[0], ejd[0], ejd[1], ejd[2], m_brazos)
mano_abierta("GL_Brazo_I_Mano", MANO_I[0], eji[0], eji[1], eji[2], m_brazos)
