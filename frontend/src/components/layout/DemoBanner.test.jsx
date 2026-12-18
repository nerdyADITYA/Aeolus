import { render, screen } from '@testing-library/react';
import App from '../../App.jsx';
import { mockFetch, readySite } from '../../test/mockApi.js';

vi.mock('react-leaflet', () => ({
  MapContainer: ({ children }) => <div>{children}</div>,
  TileLayer: () => null,
  CircleMarker: () => null,
  useMap: () => ({ flyTo: vi.fn(), getZoom: () => 9 }),
  useMapEvents: () => null,
}));

// Aditya: in the online demo (health says demo: true) the notice is shown and the actions that need training are switched off.
describe('online demo', () => {
  it('shows the notice and disables the actions that need training', async () => {
    mockFetch({ 'GET /api/health': { status: 'ok', demo: true }, 'GET /api/site': readySite() });
    render(<App />);
    expect(await screen.findByText('Demo only.')).toBeInTheDocument();
    expect(screen.getByText(/free tiers of Vercel and Render/)).toBeInTheDocument();
    expect(await screen.findByRole('button', { name: 'Replace site and re-run' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Refresh data' })).toBeDisabled();
  });
});
