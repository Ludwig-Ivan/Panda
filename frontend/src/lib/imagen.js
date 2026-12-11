// Normaliza la foto de una comida antes de subirla: recorte cuadrado centrado y escala a LADO×LADO px.
// Así el modelo de visión siempre recibe el mismo formato, sin importar la cámara, la orientación o el tamaño.
// Respeta la orientación EXIF (fotos de celular giradas) y devuelve un JPEG.

export const LADO_FOTO = 640
const CALIDAD = 0.9

async function decodificar(file) {
  if ('createImageBitmap' in window) {
    try {
      return await createImageBitmap(file, { imageOrientation: 'from-image' })
    } catch {
      // Algunos navegadores no aceptan la opción; se intenta con <img>.
    }
  }
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file)
    const img = new Image()
    img.onload = () => { URL.revokeObjectURL(url); resolve(img) }
    img.onerror = () => { URL.revokeObjectURL(url); reject(new Error('No se pudo leer la imagen')) }
    img.src = url
  })
}

/**
 * @param {File} file foto original (cualquier formato que el navegador pueda leer)
 * @returns {Promise<{ file: File, original: { w: number, h: number } }>}
 */
export async function normalizarFoto(file, lado = LADO_FOTO) {
  const img = await decodificar(file)
  const w = img.width ?? img.naturalWidth
  const h = img.height ?? img.naturalHeight
  if (!w || !h) throw new Error('Imagen vacía')

  // Recorte cuadrado centrado (como object-fit: cover).
  const corte = Math.min(w, h)
  const sx = (w - corte) / 2
  const sy = (h - corte) / 2

  const canvas = document.createElement('canvas')
  canvas.width = lado
  canvas.height = lado
  const ctx = canvas.getContext('2d')
  ctx.imageSmoothingEnabled = true
  ctx.imageSmoothingQuality = 'high'
  ctx.fillStyle = '#fff' // las PNG con transparencia quedan sobre blanco, no negro
  ctx.fillRect(0, 0, lado, lado)
  ctx.drawImage(img, sx, sy, corte, corte, 0, 0, lado, lado)
  img.close?.()

  const blob = await new Promise((resolve, reject) =>
    canvas.toBlob((b) => (b ? resolve(b) : reject(new Error('No se pudo convertir la imagen'))), 'image/jpeg', CALIDAD),
  )
  const nombre = (file.name || 'comida').replace(/\.[^.]+$/, '') + '.jpg'
  return { file: new File([blob], nombre, { type: 'image/jpeg' }), original: { w, h } }
}
