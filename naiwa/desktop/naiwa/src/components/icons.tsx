type IconName = 'plus' | 'chat' | 'settings' | 'arrow' | 'stop' | 'minus' | 'close' | 'panel' | 'maximize' | 'gallery'
const paths: Record<IconName, string> = {
  plus: 'M12 5v14M5 12h14', chat: 'M20 11a7 7 0 0 1-7 7H6l2-3a7 7 0 1 1 12-4Z',
  settings: 'M12 8.5a3.5 3.5 0 1 0 0 7 3.5 3.5 0 0 0 0-7ZM12 3v2m0 14v2M3 12h2m14 0h2M5.6 5.6l1.5 1.5m9.8 9.8 1.5 1.5m0-12.8-1.5 1.5m-9.8 9.8-1.5 1.5',
  arrow: 'M12 19V5M6 11l6-6 6 6', stop: 'M8 8h8v8H8z', minus: 'M5 12h14', close: 'm6 6 12 12M6 18 18 6',
  panel: 'M4 5h16v14H4zM9 5v14', maximize: 'M6 6h12v12H6z', gallery: 'M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z',
}
export function Icon({ name }: { name: IconName }) {
  return <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.55" strokeLinecap="round" strokeLinejoin="round"><path d={paths[name]} /></svg>
}
