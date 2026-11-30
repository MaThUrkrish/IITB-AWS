/**
 * HISAAB — dependency-free hash router.
 * window.location.hash  →  "#/app/invoices"
 */
import { useEffect, useState, useCallback } from 'react'

function currentPath() {
  const h = window.location.hash || '#/'
  return h.replace(/^#/, '') || '/'
}

export function navigate(path) {
  if (currentPath() === path) return
  window.location.hash = '#' + path
}

export function useRoute() {
  const [path, setPath] = useState(currentPath())
  useEffect(() => {
    const onChange = () => {
      setPath(currentPath())
      window.scrollTo({ top: 0 })
    }
    window.addEventListener('hashchange', onChange)
    return () => window.removeEventListener('hashchange', onChange)
  }, [])
  return path
}

export function Link({ to, children, className, ...rest }) {
  const onClick = useCallback((e) => {
    e.preventDefault()
    navigate(to)
  }, [to])
  return (
    <a href={'#' + to} onClick={onClick} className={className} {...rest}>
      {children}
    </a>
  )
}
