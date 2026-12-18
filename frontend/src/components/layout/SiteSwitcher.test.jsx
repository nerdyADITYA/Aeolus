import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import App from '../../App.jsx';
import { setSiteSlug } from '../../api/client.js';
import { mockFetch, readySite } from '../../test/mockApi.js';

vi.mock('react-leaflet', () => ({
  MapContainer: ({ children }) => <div>{children}</div>,
  TileLayer: () => null,
  CircleMarker: () => null,
  useMap: () => ({ flyTo: vi.fn(), getZoom: () => 9 }),
  useMapEvents: () => null,
}));

// Aditya: the online demo offers several prepared cities; the picker switches which one every request reads (?site=<slug>).
describe('demo site picker', () => {
  afterEach(() => {
    setSiteSlug(null);
    window.localStorage.clear();
    window.history.replaceState(null, '', '/');
  });

  it('lists the demo sites and sends the chosen one on every request', async () => {
    const fetchMock = mockFetch({
      'GET /api/health': { status: 'ok', demo: true },
      'GET /api/sites': [{ slug: 'ahmedabad', name: 'Ahmedabad' }, { slug: 'surat', name: 'Surat' }],
      'GET /api/site': ({ url }) => readySite({ name: url.includes('site=surat') ? 'Surat' : 'Ahmedabad' }),
    });
    render(<App />);
    const picker = await screen.findByRole('combobox', { name: 'Site' });   // replaces the Site name field in the form
    expect(picker).toHaveValue('ahmedabad');
    await userEvent.selectOptions(picker, 'surat');
    await waitFor(() => expect(fetchMock.calls.some((c) => c.path === '/api/site' && c.url.includes('site=surat'))).toBe(true));
    expect(await screen.findByRole('combobox', { name: 'Site' })).toHaveValue('surat');   // the page remounts on the new site
    expect(screen.queryByRole('textbox', { name: 'Site name' })).toBeNull();
    expect(window.localStorage.getItem('aeolus.demoSite')).toBe('surat');
    expect(window.location.search).toBe('?site=surat');
  });
});
