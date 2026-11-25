import logoMark from '../assets/logo-mark.png';

interface GlanceLogoProps {
  className?: string;
  alt?: string;
  forceTheme?: 'dark' | 'light';
}

export function GlanceLogo({ className = 'w-6 h-6', alt = 'Glance', forceTheme }: GlanceLogoProps) {
  const toneClass =
    forceTheme === 'dark'
      ? ''
      : forceTheme === 'light'
        ? 'invert'
        : 'invert dark:invert-0';

  return (
    <img
      src={logoMark}
      alt={alt}
      draggable={false}
      className={`object-contain select-none pointer-events-none ${toneClass} ${className}`}
    />
  );
}
