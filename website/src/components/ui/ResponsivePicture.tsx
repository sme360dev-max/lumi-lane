import { cmsPhoto } from '@/lib/cmsPhotos';

interface ResponsivePictureProps {
  /** Base name in /public/assets/img, e.g. "coffee". */
  name: string;
  /** Its place in Django admin (Website content), when that is not the name. */
  slot?: string;
  widths: readonly number[];
  sizes: string;
  alt: string;
  width: number;
  height: number;
  className?: string;
  priority?: boolean;
  fetchPriority?: 'high' | 'low' | 'auto';
}

const src = (file: string, w: number, ext: 'avif' | 'webp') => `${file}-${w}.${ext}`;
const srcSet = (file: string, widths: readonly number[], ext: 'avif' | 'webp') =>
  widths.map((w) => `${src(file, w, ext)} ${w}w`).join(', ');

/** AVIF + WebP <picture> with width/height set so the layout never shifts. A photo uploaded in the admin takes its place. */
export function ResponsivePicture({
  name,
  slot = name,
  widths: ownWidths,
  sizes,
  alt,
  width,
  height,
  className,
  priority,
  fetchPriority,
}: ResponsivePictureProps) {
  const uploaded = cmsPhoto(slot);
  const file = uploaded?.file ?? `/assets/img/${name}`;
  const widths = uploaded?.widths ?? ownWidths;
  const fallback = widths[Math.min(1, widths.length - 1)] ?? widths[0] ?? 800;
  return (
    <picture>
      <source type="image/avif" srcSet={srcSet(file, widths, 'avif')} sizes={sizes} />
      <source type="image/webp" srcSet={srcSet(file, widths, 'webp')} sizes={sizes} />
      <img
        src={src(file, fallback, 'webp')}
        width={uploaded?.width ?? width}
        height={uploaded?.height ?? height}
        alt={alt && (uploaded?.alt || alt)}
        className={className}
        decoding="async"
        loading={priority ? 'eager' : 'lazy'}
        fetchPriority={fetchPriority}
      />
    </picture>
  );
}
