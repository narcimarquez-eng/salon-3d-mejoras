
relieve("SO_Cuerpo", REL_CUERPO, m_cuerpo, 4, AJ_CUERPO)
# Pies aparte: forma del perfil (puntera, empeine, talón) y ancho del frente
relieve("SO_Pie_D", REL_PIE_D, m_cabeza, 4, AJ_PIE_D, True)
relieve("SO_Pie_I", REL_PIE_I, m_cabeza, 4, AJ_PIE_I, True)
relieve("SO_Cabeza", REL_CABEZA, m_cabeza, 4, AJ_CABEZA)
# Brazos aparte (solapados 8 px con el tronco): al animar cada uno solo sigue a sus huesos
relieve("SO_Brazo_I", REL_BRAZO_I, m_brazos, 4, AJ_BRAZO_I)
relieve("SO_Brazo_D", REL_BRAZO_D, m_brazos, 4, AJ_BRAZO_D)
# Cuello: tubo por dentro, de la cabeza al peto, para que no quede hueco al moverse
tubo("SO_Cuello", [[0.0, 0.0, z_de(180)], [0.0, 0.0, z_de(210)], [0.0, 0.0, z_de(255)]],
     [0.042, 0.045, 0.05], m_cuerpo, n=10)
# Espada (rígida con la mano al animar) en el puño derecho, como las de Armaduras-glb, y la mano
# izquierda abierta (las dos con "Brazo" en el nombre: siguen al brazo separado)
relieve_espada("SO_Espada", REL_ESPADA, m_espada, 3)
mano_cerrada("SO_Brazo_D_Mano", MD_W, MD_EX, MD_EY, MD_EZ, m_brazos)
mano_abierta("SO_Brazo_I_Mano", MI_W, MI_EX, MI_EY, MI_EZ, m_brazos)
