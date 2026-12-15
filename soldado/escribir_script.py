"""Monta soldado.py: cabecera (funciones y vistas) + datos del relieve + piezas finales.

    cd soldado/fotos && python3 ../generar_relieve.py && cd .. && python3 escribir_script.py
"""
import re

datos = open('fotos/datos.py').read()
y = re.search(r'Y_MANO = (-?[0-9.]+)', datos).group(1)
datos = re.sub(r'Y_MANO = .*\n', '', datos)
cab = open('cabecera_soldado.py').read().replace('Y_MANO = -0.025', 'Y_MANO = ' + y)
open('soldado.py', 'w').write(cab + '\n' + datos + open('final_soldado.py').read())
