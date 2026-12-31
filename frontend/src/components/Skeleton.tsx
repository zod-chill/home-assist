export interface SkeletonProps {
  /** number of placeholder bars/rows to render (default 3) */
  rows?: number;
  /** height of each placeholder — number means px, string is passed through */
  height?: number | string;
  /** extra class on the stack (e.g. "skeleton-grid" for card geometry) */
  className?: string;
}

/**
 * Shimmer placeholder matching card/row geometry. `rows` bars, each `height`
 * tall; the shimmer itself is the `shimmer` keyframe in motion.css and is
 * suppressed under reduced motion.
 */
export function Skeleton({ rows = 3, height, className }: SkeletonProps) {
  const count = Math.max(1, Math.floor(rows));
  const style =
    height == null
      ? undefined
      : { height: typeof height === 'number' ? `${height}px` : height };
  return (
    <div
      className={className ? `skeleton-stack ${className}` : 'skeleton-stack'}
      aria-hidden="true"
    >
      {Array.from({ length: count }, (_, index) => (
        <div key={index} className="skeleton" style={style} />
      ))}
    </div>
  );
}