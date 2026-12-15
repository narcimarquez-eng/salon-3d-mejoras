"""Monta soldado.py (imagen realista, principal) y soldado_albedo.py: cabecera (funciones y vistas) + datos del relieve + piezas finales.

    cd soldado/fotos && python3 ../generar_relieve.py && cd .. && python3 escribir_script.py
"""
import re

datos = open('fotos/datos.py').read()
y = re.search(r'Y_MANO = (-?[0-9.]+)', datos).group(1)
datos = re.sub(r'Y_MANO = .*\n', '', datos)
cab = open('cabecera_soldado.py').read().replace('Y_MANO = -0.025', 'Y_MANO = ' + y)
todo = cab + '\n' + datos + open('final_soldado.py').read()
# principal (imagen realista) y la versión con el albedo
open('soldado.py', 'w').write(todo)
open('soldado_albedo.py', 'w').write(todo.replace('HOJA = "soldado_foto_atlas"', 'HOJA = "soldado_atlas"'))
