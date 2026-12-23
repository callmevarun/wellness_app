// The Kenkou mark: a sprout above a curved "hand". Inline SVG, so CSS can colour it per theme.
export default function Logo({ size = 32 }: { size?: number }) { // width and height in pixels, 32 unless told otherwise
  return (
    // viewBox: draw on a 100x100 grid, scaled to any size. aria-hidden: decoration, the name is read out instead
    <svg className="logo" width={size} height={size} viewBox="15 15 70 70" aria-hidden="true" focusable="false">
      <path className="logo-deep" d="M49 45C34 45 26 35 26 22C40 22 49 31 49 45Z" /> {/* left leaf: two curves, closed with Z */}
      <path className="logo-bright" d="M51 45C66 45 74 35 74 22C60 22 51 31 51 45Z" /> {/* right leaf: the mirror image */}
      <path className="logo-line" d="M50 42V66M23 65Q50 89 77 65" /> {/* stem (V = vertical line), then the curve (Q) */}
    </svg>
  )
}