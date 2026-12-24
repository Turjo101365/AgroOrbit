import { Loader, Monitor, ServerCog } from 'lucide-react';
import { useApp } from '../../state';

/** Shows where a number came from: the server's rule engine, or this browser. */
export function ScoredBy({ server, loading }: { server: boolean; loading: boolean }) {
  const { t } = useApp();
  if (loading && !server) return <span className="src-pill wait"><Loader size={13} aria-hidden className="spin" /> {t('Checking with the server…', 'সার্ভারে যাচাই হচ্ছে…')}</span>;
  return server
    ? <span className="src-pill live"><ServerCog size={13} aria-hidden /> {t('Scored by the server rule engine', 'সার্ভারের নিয়ম ইঞ্জিনে স্কোর')}</span>
    : <span className="src-pill"><Monitor size={13} aria-hidden /> {t('Scored in this browser', 'এই ব্রাউজারে স্কোর')}</span>;
}
