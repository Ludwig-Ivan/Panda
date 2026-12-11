import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { Link } from 'react-router-dom'

// Respuesta del asistente con formato Markdown. react-markdown no interpreta HTML crudo, así que el texto
// del modelo no puede inyectar etiquetas ni scripts. Las imágenes se omiten (el asistente solo explica la app).
const RUTA_INTERNA = /^\/(?!\/)/

function Enlace({ href = '', children, onNavegar }) {
  if (RUTA_INTERNA.test(href)) return <Link to={href} onClick={onNavegar}>{children}</Link>
  if (!/^https?:\/\//i.test(href) && !/^mailto:/i.test(href)) return <span>{children}</span>
  return <a href={href} target="_blank" rel="noopener noreferrer">{children}</a>
}

export default function MensajeMarkdown({ texto, onNavegar }) {
  return (
    <ReactMarkdown
      remarkPlugins={[remarkGfm]}
      disallowedElements={['img']}
      unwrapDisallowed
      components={{ a: (props) => <Enlace {...props} onNavegar={onNavegar} /> }}
    >
      {texto}
    </ReactMarkdown>
  )
}
