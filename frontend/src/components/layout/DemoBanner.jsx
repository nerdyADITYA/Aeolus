import { useDemo } from '../../hooks/useDemo.js';

/** Aditya: shown only on the online demo (backend demo mode). Explains why nothing here can be prepared, run or refreshed. */
export default function DemoBanner() {
  const demo = useDemo();
  if (!demo) return null;
  return (
    <div className="banner" role="note" style={{ marginBottom: 12 }}>
      <strong>Demo only.</strong> This live site shows a precomputed site: its data, model results and forecasts were generated beforehand
      on a local machine. The project is deployed on the free tiers of Vercel and Render, which cannot train models, so preparing a site,
      running new forecasts, refreshing data and changing settings are switched off here. Run the project locally to use all features.
    </div>
  );
}
