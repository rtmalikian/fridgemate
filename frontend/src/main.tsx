import React, { useEffect, useMemo, useState } from 'react';
import { createRoot } from 'react-dom/client';
import './styles.css';

type Alert = {
  id: string;
  level: string;
  title: string;
  message: string;
};

type InventoryItem = {
  id: string;
  name: string;
  category: string;
  location: string;
  quantity: number;
  unit: string;
  status: string;
  confidence: number;
  confirmed: boolean;
  expected_use_by_date?: string | null;
  detection_id?: string | null;
  detection_label?: string | null;
  detection_bbox?: number[] | null;
  review_image_url?: string | null;
};

type CameraStatus = {
  zone: string;
  index: number;
  status: string;
  last_capture_at?: string | null;
  last_snapshot_path?: string | null;
  brightness?: number | null;
  blur_score?: number | null;
  message: string;
};

type RecipeSuggestion = {
  recipe: {
    id: string;
    name: string;
    tags: string[];
    ingredients: string[];
    steps: string[];
    budget_stretch: boolean;
  };
  score: number;
  available: string[];
  missing: string[];
  uses_soon: string[];
};

type ManualLocation = {
  value: string;
  label: string;
};

const api = async <T,>(path: string, options?: RequestInit): Promise<T> => {
  const response = await fetch(`/api${path}`, {
    headers: { 'Content-Type': 'application/json', ...(options?.headers ?? {}) },
    ...options,
  });
  if (!response.ok) throw new Error(await response.text());
  return response.json() as Promise<T>;
};

function App() {
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [inventory, setInventory] = useState<InventoryItem[]>([]);
  const [cameras, setCameras] = useState<CameraStatus[]>([]);
  const [recipes, setRecipes] = useState<RecipeSuggestion[]>([]);
  const [caregiver, setCaregiver] = useState<Record<string, unknown>>({});
  const [pantryDue, setPantryDue] = useState<boolean>(true);
  const [serverUrl, setServerUrl] = useState<string>('http://fridgemate.local:8000');
  const [manualLocations, setManualLocations] = useState<ManualLocation[]>([
    { value: 'fridge_top', label: 'Fridge top' },
    { value: 'fridge_middle', label: 'Fridge middle' },
    { value: 'fridge_bottom', label: 'Fridge bottom' },
    { value: 'fridge_top_drawer', label: 'Fridge top drawer' },
    { value: 'fridge_bottom_drawer', label: 'Fridge bottom drawer' },
    { value: 'fridge_door', label: 'Fridge door' },
    { value: 'freezer', label: 'Freezer' },
    { value: 'freezer_drawer', label: 'Freezer drawer' },
    { value: 'pantry', label: 'Pantry' },
  ]);
  const [newItemName, setNewItemName] = useState('');
  const [newItemLocation, setNewItemLocation] = useState('pantry');
  const [manualPhotoLocation, setManualPhotoLocation] = useState('pantry');
  const [uploadMessage, setUploadMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = async () => {
    setError(null);
    try {
      const [nextAlerts, nextInventory, nextCameras, nextRecipes, nextCaregiver, pantry, pairing, profile] =
        await Promise.all([
          api<Alert[]>('/alerts'),
          api<InventoryItem[]>('/inventory'),
          api<CameraStatus[]>('/cameras/status'),
          api<RecipeSuggestion[]>('/recipes/suggestions'),
          api<Record<string, unknown>>('/caregiver/summary'),
          api<{ due: boolean }>('/pantry/reminder'),
          api<{ server_url: string }>('/mobile/pairing-qr'),
          api<{ manual_upload_locations?: ManualLocation[] }>('/config/profile'),
        ]);
      setAlerts(nextAlerts);
      setInventory(nextInventory);
      setCameras(nextCameras);
      setRecipes(nextRecipes);
      setCaregiver(nextCaregiver);
      setPantryDue(pantry.due);
      setServerUrl(pairing.server_url);
      if (profile.manual_upload_locations?.length) {
        setManualLocations(profile.manual_upload_locations);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load Fridgemate.');
    }
  };

  useEffect(() => {
    load();
  }, []);

  const runCapture = async () => {
    setBusy(true);
    setError(null);
    try {
      const snapshots = await api<Array<{ id: string }>>('/captures/run', { method: 'POST' });
      for (const snapshot of snapshots) {
        await api(`/detections/process/${snapshot.id}`, { method: 'POST' });
      }
      await load();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Capture failed.');
    } finally {
      setBusy(false);
    }
  };

  const updateReviewItem = async (item: InventoryItem, updates: Partial<InventoryItem>) => {
    await api(`/inventory/${item.id}`, {
      method: 'PATCH',
      body: JSON.stringify(updates),
    });
    await load();
  };

  const confirmItem = async (item: InventoryItem, label?: string) => {
    const nextName = label?.trim() || item.name;
    await updateReviewItem(item, { name: nextName, confirmed: true });
  };

  const markNotFood = async (item: InventoryItem) => {
    await updateReviewItem(item, {
      name: 'not_food',
      category: 'not_food',
      status: 'not_food',
      confirmed: true,
    });
  };

  const addManualItem = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!newItemName.trim()) return;
    await api('/inventory', {
      method: 'POST',
      body: JSON.stringify({ name: newItemName.trim(), location: newItemLocation, category: 'manual', confirmed: true }),
    });
    setNewItemName('');
    await load();
  };

  const uploadManualPhotos = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const files = event.target.files;
    if (!files?.length) return;
    setUploadMessage(null);
    const body = new FormData();
    body.append('location', manualPhotoLocation);
    Array.from(files).forEach((file: File) => body.append('files', file));
    const response = await fetch('/api/manual/photos', { method: 'POST', body });
    if (!response.ok) {
      setError(await response.text());
      return;
    }
    const payload = await response.json() as { uploaded: number; detections_created: number; location: string };
    setUploadMessage(
      `Uploaded ${payload.uploaded} photo${payload.uploaded === 1 ? '' : 's'} for ${formatZone(payload.location)}. ` +
      `Created ${payload.detections_created} detection${payload.detections_created === 1 ? '' : 's'} for review.`,
    );
    event.target.value = '';
    await load();
  };

  const expiringSoon = useMemo(
    () => inventory.filter((item) => ['use_soon', 'likely_spoiled', 'unknown'].includes(item.status)),
    [inventory],
  );

  return (
    <main className="app-shell">
      <header className="topbar">
        <div>
          <h1>Fridgemate</h1>
          <p>Local-first food tracking for calmer fridge and pantry decisions.</p>
        </div>
        <div className="topbar-actions">
          <button onClick={runCapture} disabled={busy}>{busy ? 'Checking...' : 'Run capture'}</button>
          <button className="secondary" onClick={load}>Refresh</button>
        </div>
      </header>

      {error && <div className="notice danger">{error}</div>}

      <section className="summary-grid">
        <Metric label="Tracked items" value={inventory.length} />
        <Metric label="Use soon" value={expiringSoon.length} />
        <Metric label="Needs review" value={inventory.filter((item) => !item.confirmed).length} />
        <Metric label="Pantry due" value={pantryDue ? 'Yes' : 'No'} />
      </section>

      <section className="workspace">
        <div className="column main-column">
          <Panel title="Use First">
            {expiringSoon.length === 0 ? (
              <EmptyState text="No urgent food alerts yet." />
            ) : (
              <div className="item-list">
                {expiringSoon.map((item) => <InventoryRow key={item.id} item={item} onConfirm={confirmItem} onNotFood={markNotFood} />)}
              </div>
            )}
          </Panel>

          <Panel title="Inventory">
            <form className="manual-form" onSubmit={addManualItem}>
              <input
                aria-label="Item name"
                value={newItemName}
                onChange={(event) => setNewItemName(event.target.value)}
                placeholder="Add item manually"
              />
              <select
                aria-label="Location"
                value={newItemLocation}
                onChange={(event) => setNewItemLocation(event.target.value)}
              >
                {manualLocations.map((location) => (
                  <option key={location.value} value={location.value}>{location.label}</option>
                ))}
              </select>
              <button type="submit">Add</button>
            </form>
            {inventory.length === 0 ? (
              <EmptyState text="Run fixture capture to seed the prototype inventory." />
            ) : (
              <div className="item-list">
                {inventory.map((item) => <InventoryRow key={item.id} item={item} onConfirm={confirmItem} onNotFood={markNotFood} />)}
              </div>
            )}
          </Panel>

          <Panel title="Recipe Suggestions">
            {recipes.length === 0 ? (
              <EmptyState text="Recipes appear once matching ingredients are tracked." />
            ) : (
              <div className="recipe-list">
                {recipes.map((suggestion) => (
                  <article className="recipe" key={suggestion.recipe.id}>
                    <div>
                      <h3>{suggestion.recipe.name}</h3>
                      <p>Available: {suggestion.available.join(', ') || 'none'}</p>
                      <p>Missing: {suggestion.missing.join(', ') || 'nothing'}</p>
                    </div>
                    <span className="score">{Math.round(suggestion.score * 100)}%</span>
                  </article>
                ))}
              </div>
            )}
          </Panel>
        </div>

        <aside className="column side-column">
          <Panel title="Camera Health">
            <div className="camera-list">
              {cameras.map((camera) => (
                <div className="camera" key={camera.zone}>
                  <div>
                    <strong>{formatZone(camera.zone)}</strong>
                    <p>{camera.message}</p>
                  </div>
                  <StatusBadge status={camera.status} />
                </div>
              ))}
            </div>
          </Panel>

          <Panel title="Alerts">
            <div className="alert-list">
              {alerts.slice(0, 8).map((alert) => (
                <div className="alert" key={alert.id}>
                  <strong>{alert.title}</strong>
                  <p>{alert.message}</p>
                </div>
              ))}
            </div>
          </Panel>

          <Panel title="Manual Photo Upload">
            <p className="support-text">
              Upload fridge, freezer, or pantry photos. Fridgemate will create local detection regions that need confirmation.
            </p>
            <select
              aria-label="Manual photo location"
              className="full-control"
              value={manualPhotoLocation}
              onChange={(event) => setManualPhotoLocation(event.target.value)}
            >
              {manualLocations.map((location) => (
                <option key={location.value} value={location.value}>{location.label}</option>
              ))}
            </select>
            <label className="upload-button">
              Upload and detect photos
              <input type="file" multiple accept="image/*,.svg" onChange={uploadManualPhotos} />
            </label>
            {uploadMessage && <p className="success-text">{uploadMessage}</p>}
          </Panel>

          <Panel title="Caregiver Summary">
            <dl className="caregiver">
              <div><dt>Inventory</dt><dd>{String(caregiver.inventory_count ?? 0)}</dd></div>
              <div><dt>Use soon</dt><dd>{String(caregiver.use_soon_count ?? 0)}</dd></div>
              <div><dt>Needs review</dt><dd>{String(caregiver.needs_confirmation_count ?? 0)}</dd></div>
            </dl>
          </Panel>

          <Panel title="Android Pairing">
            <p className="support-text">Connect the companion app to this local server.</p>
            <code>{serverUrl}</code>
          </Panel>
        </aside>
      </section>
    </main>
  );
}

function Panel({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="panel">
      <h2>{title}</h2>
      {children}
    </section>
  );
}

function Metric({ label, value }: { label: string; value: number | string }) {
  return (
    <div className="metric">
      <span>{label}</span>
      <strong>{value}</strong>
    </div>
  );
}

function EmptyState({ text }: { text: string }) {
  return <p className="empty">{text}</p>;
}

function InventoryRow({
  item,
  onConfirm,
  onNotFood,
}: {
  item: InventoryItem;
  onConfirm: (item: InventoryItem, label?: string) => void;
  onNotFood: (item: InventoryItem) => void;
}) {
  const [label, setLabel] = useState(item.name === 'unknown' ? '' : item.name);
  const needsReview = !item.confirmed;

  const saveLabel = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    onConfirm(item, label);
  };

  return (
    <article className={`inventory-row${needsReview ? ' needs-review' : ''}`}>
      {needsReview && item.review_image_url && (
        <img className="review-thumb" src={item.review_image_url} alt={`Review ${item.name}`} />
      )}
      <div className="inventory-content">
        <div>
          <h3>{item.name}</h3>
          <p>{formatZone(item.location)} · {item.quantity} {item.unit} · {Math.round(item.confidence * 100)}% confidence</p>
          {needsReview && item.detection_id && <p>Training candidate: {item.detection_id}</p>}
        </div>
        {needsReview && (
          <form className="review-form" onSubmit={saveLabel}>
            <input
              aria-label={`Correct label for ${item.name}`}
              value={label}
              onChange={(event) => setLabel(event.target.value)}
              placeholder="What is this item?"
            />
            <button className="small" type="submit">Save label</button>
            <button className="small secondary" type="button" onClick={() => onNotFood(item)}>Not food</button>
          </form>
        )}
      </div>
      <div className="row-actions">
        <StatusBadge status={item.confirmed ? item.status : 'needs_confirmation'} />
        {!needsReview && item.review_image_url && (
          <img className="confirmed-thumb" src={item.review_image_url} alt="" />
        )}
      </div>
    </article>
  );
}

function StatusBadge({ status }: { status: string }) {
  return <span className={`status status-${status}`}>{status.replaceAll('_', ' ')}</span>;
}

function formatZone(value: string) {
  return value.replaceAll('_', ' ');
}

createRoot(document.getElementById('root')!).render(<App />);
