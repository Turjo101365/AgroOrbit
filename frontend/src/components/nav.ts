import { CalendarRange, CloudRain, House, LandPlot, Leaf, MessagesSquare, ThermometerSun, Trophy, type LucideIcon } from 'lucide-react';
import type { Pair } from '../data';

export const NAV: { to: string; name: Pair; icon: LucideIcon }[] = [
  { to: '/', name: ['Overview', 'সারসংক্ষেপ'], icon: House },
  { to: '/field', name: ['Field', 'জমি'], icon: LandPlot },
  { to: '/climate', name: ['Climate', 'জলবায়ু'], icon: ThermometerSun },
  { to: '/planner', name: ['Planner', 'প্ল্যানার'], icon: CalendarRange },
  { to: '/compare', name: ['Compare', 'তুলনা'], icon: Trophy },
  { to: '/stress', name: ['Stress test', 'ঝুঁকি পরীক্ষা'], icon: CloudRain },
  { to: '/health', name: ['Crop health', 'ফসলের স্বাস্থ্য'], icon: Leaf },
  { to: '/ask', name: ['Ask AgroOrbit', 'জিজ্ঞাসা'], icon: MessagesSquare },
];
