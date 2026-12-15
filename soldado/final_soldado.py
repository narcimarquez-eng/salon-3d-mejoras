
relieve("SO_Cuerpo", REL_CUERPO, m_cuerpo, 3, AJ_CUERPO)
# Pies aparte: forma del perfil (puntera, empeine, talón) y ancho del frente
relieve("SO_Pie_D", REL_PIE_D, m_cabeza, 3, AJ_PIE_D, True)
relieve("SO_Pie_I", REL_PIE_I, m_cabeza, 3, AJ_PIE_I, True)
relieve("SO_Cabeza", REL_CABEZA, m_cabeza, 3, AJ_CABEZA)
# Brazos aparte (solapados 8 px con el tronco): al animar cada uno solo sigue a sus huesos
relieve("SO_Brazo_I", REL_BRAZO_I, m_brazos, 3, AJ_BRAZO_I)
relieve("SO_Brazo_D", REL_BRAZO_D, m_brazos, 3, AJ_BRAZO_D)
# Cuello: tubo por dentro, de la cabeza al peto, para que no quede hueco al moverse
tubo("SO_Cuello", [[0.0, 0.0, z_de(112)], [0.0, 0.0, z_de(135)], [0.0, 0.0, z_de(165)]],
     [0.042, 0.045, 0.05], m_cuerpo, n=10)
# Espada (rígida con la mano al animar) y puño derecho cerrado sobre la empuñadura
relieve_espada("SO_Espada", REL_ESPADA, m_espada, 2)
puno("SO_Brazo_D_Mano", [X_ESP, Y_MANO, Z_AGARRE], [0.0, 0.0, -1.0], [1.0, 0.0, 0.0], m_brazos)
