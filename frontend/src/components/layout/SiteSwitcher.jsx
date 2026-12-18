import PropTypes from 'prop-types';
import { getSites } from '../../api/endpoints.js';
import { setSiteSlug } from '../../api/client.js';
import { useApi } from '../../hooks/useApi.js';
import { useDemo } from '../../hooks/useDemo.js';

const KEY = 'aeolus.demoSite';

// Aditya: the online demo offers several prepared cities. The choice comes from ?site= in the address (so a link opens that city), else
// from the last choice in this browser. It is handed to the API client before the first request.
export function initialSlug() {
  let slug = null;
  try {
    slug = new URLSearchParams(window.location.search).get('site') || window.localStorage.getItem(KEY);
  } catch { /* storage can be blocked; fall back to the default site */ }
  setSiteSlug(slug);
  return slug;
}

export function chooseSlug(slug) {
  setSiteSlug(slug);
  try {
    window.localStorage.setItem(KEY, slug);
    const url = new URL(window.location.href);
    url.searchParams.set('site', slug);
    window.history.replaceState(null, '', url);
  } catch { /* the choice still applies for this visit */ }
}

/** Dropdown of the demo's prepared sites. Renders nothing outside the demo or when there is only one site. */
export default function SiteSwitcher({ slug, onChange }) {
  const demo = useDemo();
  const { data: sites } = useApi(getSites, [], { enabled: demo });
  if (!demo || !sites || sites.length < 2) return null;
  const current = sites.some((s) => s.slug === slug) ? slug : sites[0].slug;   // an unknown or missing slug means the default site
  return (
    <div style={{ marginBottom: 12 }}>
      <label>
        Demo site{' '}
        <select value={current} onChange={(e) => onChange(e.target.value)}>
          {sites.map((s) => <option key={s.slug} value={s.slug}>{s.name}</option>)}
        </select>
      </label>
    </div>
  );
}
SiteSwitcher.propTypes = { slug: PropTypes.string, onChange: PropTypes.func.isRequired };
