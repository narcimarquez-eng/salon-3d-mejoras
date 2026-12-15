"""Monta soldado2.py: cabecera (funciones y vistas) + datos del relieve + piezas finales.

    cd soldado2/fotos && python3 ../generar_relieve.py && cd .. && python3 escribir_script.py
"""
import re

datos = open('fotos/datos.py').read()
y = re.search(r'Y_MANO = (-?[0-9.]+)', datos).group(1)
datos = re.sub(r'Y_MANO = .*\n', '', datos)
cab = open('cabecera_soldado2.py').read().replace('Y_MANO = -0.025', 'Y_MANO = ' + y)
open('soldado2.py', 'w').write(cab + '\n' + datos + open('final_soldado2.py').read())
