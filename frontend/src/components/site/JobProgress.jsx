import { useEffect, useState } from 'react';
import { useSite } from '../../state/SiteContext.jsx';
import ErrorBanner from '../common/ErrorBanner.jsx';
import Badge from '../common/Badge.jsx';

const TITLES = { setup: 'Preparing the site', forecast: 'Running the forecast', refresh: 'Refreshing data' };

// Aditya: the API sends UTC timestamps without a zone suffix, so add 'Z' or the browser would read them as local time.
const ms = (iso) => Date.parse(`${iso}Z`);
const clock = (sec) => `${Math.floor(sec / 60)}:${String(sec % 60).padStart(2, '0')}`;

/** Progress of the background job (polled every 2 s by useJob). Failed jobs stay visible until dismissed. */
export default function JobProgress() {
  const { job, jobId, pollError, dismissJob } = useSite();
  // Aditya: tick every second while the job runs so the elapsed time is live between the 2 s polls (stops once it is finished).
  const [now, setNow] = useState(Date.now());
  const running = job?.status === 'running' || job?.status === 'queued';
  useEffect(() => {
    if (!running) return undefined;
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, [running]);
  if (!jobId) return null;
  const pct = Math.round((job?.progress ?? 0) * 100);
  const failed = job?.status === 'failed';
  const done = job?.status === 'done';
  const from = job?.started_at || job?.created_at;
  const elapsed = from ? clock(Math.max(0, Math.round(((job.finished_at ? ms(job.finished_at) : now) - ms(from)) / 1000))) : null;
  return (
    <div className="card stack" aria-live="polite">
      <div className="row" style={{ justifyContent: 'space-between' }}>
        <div>
          <h3>{TITLES[job?.type] || 'Working'}</h3>
          <div className="sub mono" style={{ margin: 0 }}>job {jobId}</div>
        </div>
        <Badge tone={failed ? 'bad' : done ? 'good' : 'neutral'}>{job?.status || 'queued'}</Badge>
      </div>
      <div className="bar" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={pct} aria-label="Job progress">
        <i style={{ width: `${pct}%`, background: failed ? 'var(--bad)' : undefined }} />
      </div>
      <div className="row" style={{ justifyContent: 'space-between' }}>
        <span className="muted">{failed ? 'Stopped' : job?.message || 'Waiting for the backend…'}</span>
        <span className="mono">{elapsed && `${running ? 'Elapsed' : 'Took'} ${elapsed} · `}{pct}%</span>
      </div>
      {failed && <ErrorBanner error={job.error} onDismiss={dismissJob} />}
      {pollError && !failed && !done && <ErrorBanner error={pollError} tone="warn" />}
    </div>
  );
}
