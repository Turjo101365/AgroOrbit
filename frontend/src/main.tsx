import '@fontsource-variable/geist';
import '@fontsource-variable/geist-mono';
import '@fontsource-variable/noto-sans-bengali';
import './styles.css';
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { Layout } from './components/Layout';
import { Health } from './pages/Health';
import { Overview } from './pages/Overview';
import { Ask, Climate, Compare, Field, Planner, Stress } from './pages/Tools';
import { ApiProvider } from './api';
import { AppProvider } from './state';

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <AppProvider>
      <ApiProvider>
      <BrowserRouter>
        <Routes>
          <Route element={<Layout />}>
            <Route index element={<Overview />} />
            <Route path="field" element={<Field />} />
            <Route path="climate" element={<Climate />} />
            <Route path="planner" element={<Planner />} />
            <Route path="compare" element={<Compare />} />
            <Route path="stress" element={<Stress />} />
            <Route path="health" element={<Health />} />
            <Route path="ask" element={<Ask />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </BrowserRouter>
      </ApiProvider>
    </AppProvider>
  </StrictMode>,
);
