// Presenta una recomendación de actividad sin confundir el total con cada sesión.
// El backend devuelve `duracion_min` como la suma de todas las sesiones.
export function formatoActividad(actividad) {
  const total = Number(actividad?.duracion_min ?? 0)
  const sesiones = Math.max(1, Number(actividad?.sesiones ?? 1))
  const porSesion = sesiones > 1 ? Math.round(total / sesiones) : total

  return {
    total,
    sesiones,
    porSesion,
    // Texto corto para listas: "45 min × 4 sesiones" o "45 min".
    corto: sesiones > 1 ? `${porSesion} min × ${sesiones} sesiones` : `${total} min`,
    // Detalle para la tarjeta: aclara cuánto es por sesión y cuánto en total.
    detalle: sesiones > 1 ? `${sesiones} sesiones · ${total} min en total` : 'en una sesión',
  }
}
