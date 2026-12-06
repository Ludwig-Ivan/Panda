"""Estimación de calorías a partir de una descripción en texto (HU-84 · SCRUM-737).

Flujo (port de la sección 10B del notebook):
  1. Qwen extrae ingredientes y gramos en JSON, validado con Pydantic (extraccion.py).
  2. Cada ingrediente se busca primero en la BAM y, si no corresponde, en USDA FoodData Central (busqueda.py).
     Qwen solo elige entre candidatos reales: nunca escribe un valor nutrimental.
  3. Los nutrientes salen de la fuente × gramos / 100; lo que no se encuentra se reporta y no se suma.
"""
