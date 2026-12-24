import { Note } from '../ui';
import { useApp } from '../../state';

/** Numbers from docs/backtest.md (main check, 2 crops a year). Shown with the bad news, not only the win. */
export function Backtest() {
  const { t, n } = useApp();
  const rows: [string, string, number][] = [['Exact search', 'পূর্ণ অনুসন্ধান', 26570], ['Aman-Boro', 'আমন-বোরো', 23473], ['Best fixed rotation (past data)', 'সেরা স্থির চক্র (অতীতের তথ্য)', 23313], ['Fair greedy', 'ন্যায্য লোভী পদ্ধতি', 23167]];
  return (
    <section className="panel">
      <h2>{t('Backtest on past years', 'অতীতের বছরে পরীক্ষা')}</h2>
      <p className="src">{t('District averages, before costs. Tk per bigha over two years; 64 districts, 5 two-year periods (2008–09 to 2017–18), Aman, Aus, Boro and wheat, 2 crops a year. Real BBS yields and harvest prices.', 'জেলার গড়, খরচ বাদের আগে। দুই বছরে বিঘাপ্রতি টাকা; ৬৪ জেলা, ৫টি দুই-বছরের সময় (২০০৮–০৯ থেকে ২০১৭–১৮), আমন, আউশ, বোরো ও গম, বছরে ২টি ফসল। বিবিএসের আসল ফলন ও কাটার সময়ের দাম।')}</p>
      <div className="scroll"><table><thead><tr><th>{t('Method', 'পদ্ধতি')}</th><th>{t('Tk per bigha', 'বিঘাপ্রতি টাকা')}</th></tr></thead>
        <tbody>{rows.map(([en, bn, v]) => <tr key={en}><th scope="row">{t(en, bn)}</th><td>{n(v.toLocaleString('en-US'))}</td></tr>)}</tbody></table></div>
      <Note>{t('The search optimises our sample rule scores, not income. Most of its lead comes from fitting one more crop into two years on rain-fed land. With 2020 BBS costs subtracted, it loses to every other method, so this does not show higher profit.', 'অনুসন্ধানটি আয় নয়, আমাদের নমুনা নিয়ম-স্কোর বাড়ায়। এর এগিয়ে থাকার বেশিরভাগ আসে বৃষ্টিনির্ভর জমিতে দুই বছরে একটি ফসল বেশি বসানো থেকে। ২০২০ সালের বিবিএস খরচ বাদ দিলে এটি অন্য সব পদ্ধতির কাছে হারে, তাই এতে বেশি লাভ প্রমাণ হয় না।')}</Note>
    </section>
  );
}
