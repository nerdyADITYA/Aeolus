import { createContext, useContext } from 'react';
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

// Aditya: App owns the chosen slug (changing it remounts the page); the picker in the site form reads and sets it through this context.
export const SiteChoiceContext = createContext({ slug: null, choose: () => {} });

/** The demo's prepared sites, or null outside the demo (or with only one site) so the normal Site name field is used. */
export function useDemoSites() {
  const demo = useDemo();
  const { data: sites } = useApi(getSites, [], { enabled: demo });
  return demo && sites && sites.length > 1 ? sites : null;
}

/** Dropdown of the demo's prepared sites; `id` ties it to its <label>. */
export function SiteSelect({ id, sites }) {
  const { slug, choose } = useContext(SiteChoiceContext);
  const current = sites.some((s) => s.slug === slug) ? slug : sites[0].slug;   // an unknown or missing slug means the default site
  return (
    <select id={id} value={current} onChange={(e) => choose(e.target.value)}>
      {sites.map((s) => <option key={s.slug} value={s.slug}>{s.name}</option>)}
    </select>
  );
}
SiteSelect.propTypes = { id: PropTypes.string.isRequired, sites: PropTypes.arrayOf(PropTypes.shape({ slug: PropTypes.string, name: PropTypes.string })).isRequired };
