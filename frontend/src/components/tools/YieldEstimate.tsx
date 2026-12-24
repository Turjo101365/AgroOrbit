import { api, useServer } from '../../api';
import { CROPS, type CropId } from '../../data';
import { useApp } from '../../state';

/** A separate, labelled estimate from the statistical yield model. It never changes a rule score. */
export function YieldEstimate({ crop }: { crop: CropId }) {
  const { t, L, n } = useApp();
  const y = useServer(() => api.yieldEstimate('Sunamganj', crop), [crop], 300);
  if (y.loading && y.data?.crop !== crop) return <p className="src">{t('Loading the yield estimate…', 'ফলনের অনুমান আসছে…')}</p>;
  if (!y.data) return <p className="src">{t('Yield estimate unavailable right now.', 'এখন ফলনের অনুমান পাওয়া যাচ্ছে না।')}</p>;
  const d = y.data;
  return (
    <div className="estimate">
      <p><b>{t('Yield estimate', 'ফলনের অনুমান')}</b> · {L(CROPS[d.crop].name)}, {t('Sunamganj', 'সুনামগঞ্জ')}, {t(`${d.target_year} harvest`, `${n(d.target_year)} সালের ফসল`)}: <b>{n(d.estimate.toFixed(2))}</b> {t('t/ha', 'টন/হেক্টর')} ({t('likely range', 'সম্ভাব্য সীমা')} {n(d.low.toFixed(2))}–{n(d.high.toFixed(2))})
        {d.confidence === 'low' && <span className="badge bad">{t('Low confidence', 'কম নির্ভরযোগ্য')}</span>}</p>
      <p className="src">{t('Estimate from a statistical model of past district yields, for a normal season. It does not change the rule score.', 'অতীতের জেলাভিত্তিক ফলনের পরিসংখ্যান মডেলের অনুমান, স্বাভাবিক মৌসুমের জন্য। এটি নিয়মের স্কোর বদলায় না।')}</p>
    </div>
  );
}
