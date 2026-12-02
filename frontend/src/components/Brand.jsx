import { Link } from 'react-router-dom'

export default function Brand({ light = false }) {
  return (
    <Link className={`brand${light ? ' brand-light' : ''}`} to="/" aria-label="FontSmart Cards home">
      <span className="brand-mark" aria-hidden="true">F</span>
      <span>fontsmart<span className="brand-accent">cards</span></span>
    </Link>
  )
}
