import { useEffect, useRef, useState } from 'react'


export function WhenNearViewport({
  children, minHeight = 1100, rootMargin = '100% 0px',
}: {
  children: React.ReactNode

  minHeight?: number
  rootMargin?: string
}) {
  const [shown, setShown] = useState(false)
  const box = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (shown) return
    const el = box.current
    if (!el) return

    if (typeof IntersectionObserver === 'undefined') {
      setShown(true)
      return
    }

    const io = new IntersectionObserver((entries) => {
      if (entries.some((e) => e.isIntersecting)) {
        setShown(true)
        io.disconnect()
      }
    }, { rootMargin })

    io.observe(el)
    return () => io.disconnect()
  }, [shown, rootMargin])

  return (
    <div ref={box} style={shown ? undefined : { minHeight }}>
      {shown ? children : (
        <div className="flex flex-col gap-4" aria-hidden>
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            {[0, 1, 2].map((i) => (
              <div key={i} className="h-64 animate-pulse rounded-xl bg-canvas-alt motion-reduce:animate-none" />
            ))}
          </div>
          <div className="grid grid-cols-[repeat(auto-fit,minmax(11rem,1fr))] gap-4">
            {[0, 1, 2].map((i) => (
              <div key={i} className="h-28 animate-pulse rounded-xl bg-canvas-alt motion-reduce:animate-none" />
            ))}
          </div>
          <div className="h-40 animate-pulse rounded-xl bg-canvas-alt motion-reduce:animate-none" />
          <div className="h-80 animate-pulse rounded-xl bg-canvas-alt motion-reduce:animate-none" />
        </div>
      )}
    </div>
  )
}
