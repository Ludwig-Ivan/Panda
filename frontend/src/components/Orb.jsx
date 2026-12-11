import { Sparkles } from 'lucide-react'

// Ícono del asistente de IA: núcleo con chispa sobre un anillo de color que gira.
// `pulse` lo anima (idle); `thinking` lo acelera para indicar que la IA está trabajando.
export default function Orb({ size = 48, pulse = true, thinking = false }) {
  const cls = `orb${pulse ? ' pulse' : ''}${thinking ? ' thinking' : ''}`
  return (
    <span className={cls} style={{ '--s': `${size}px` }} aria-hidden="true">
      <span className="orb-ring" />
      <span className="orb-core">
        <Sparkles size={Math.round(size * 0.46)} strokeWidth={2.2} />
      </span>
    </span>
  )
}
