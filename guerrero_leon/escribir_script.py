"""Monta guerrero_leon.py: cabecera (funciones y vistas) + datos del relieve + piezas finales.

    cd guerrero_leon/fotos && python3 ../generar_relieve.py && cd .. && python3 escribir_script.py
"""
datos = open('fotos/datos.py').read()
open('guerrero_leon.py', 'w').write(open('cabecera_guerrero.py').read() + '\n' + datos + open('final_guerrero.py').read())
