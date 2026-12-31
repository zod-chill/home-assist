/**
 * Topics view — the scheduled-search topic list, the create form, and the
 * per-topic summaries panel, backed by `/api/v1/topics`.
 *
 * Topics render in API order; picking one loads its stored summaries. Run
 * now reports the provider outcome (searched/stored/duplicates/filtered)
 * inline and reloads the list so next-run times move. Enabling a topic
 * makes it due immediately (backend rule); the PATCH response carries the
 * fresh next_run_at, which the row reflects without a reload.
 */
import { useCallback, useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import { ApiError, endpoints } from '../lib/api';
import type { TopicRead, TopicRunResult, TopicSummaryRead, TopicTolerance } from '../lib/types';
import { Skeleton } from '../components/Skeleton';
import { pushToast } from '../components/toastStore';

/** Flatten a thrown error into a headline plus optional detail lines. */
function describeError(err: unknown): { message: string; lines: string[] } {
  if (err instanceof ApiError) {
    const details = err.details;
    const lines =
      details && Array.isArray(details.errors)
        ? details.errors.filter((x): x is string => typeof x === 'string')
        : [];
    return { message: err.message, lines };
  }
  return { message: 'Something went wrong.', lines: [] };
}

/** Interval must be a whole number of hours within the backend's 1..720. */
function parseInterval(raw: string): number | null {
  const n = Number(raw);
  if (!Number.isInteger(n) || n < 1 || n > 720) return null;
  return n;
}

/** Human label for a timestamp; 'not scheduled' when there is none. */
function formatWhen(iso: string | null): string {
  if (!iso) return 'not scheduled';
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? '—' : d.toLocaleString();
}

const TOLERANCES: TopicTolerance[] = ['low', 'moderate', 'high'];

interface EditDraft {
  tolerance: TopicTolerance;
  interval_hours: string;
  enabled: boolean;
}

export function TopicsScreen() {
  const [topics, setTopics] = useState<TopicRead[] | null>(null);
  const [listError, setListError] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  // summaries panel
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [summaries, setSummaries] = useState<TopicSummaryRead[] | null>(null);
  const [summariesLoading, setSummariesLoading] = useState(false);
  const [summariesError, setSummariesError] = useState<string | null>(null);

  // run-now feedback, keyed by topic id (survives the post-run reload)
  const [runResults, setRunResults] = useState<Record<string, TopicRunResult>>({});
  const [runningId, setRunningId] = useState<string | null>(null);

  // create form
  const [name, setName] = useState('');
  const [query, setQuery] = useState('');
  const [tolerance, setTolerance] = useState<TopicTolerance>('moderate');
  const [intervalHours, setIntervalHours] = useState('3');
  const [enabled, setEnabled] = useState(true);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [apiError, setApiError] = useState<{ message: string; lines: string[] } | null>(null);
  const [submitting, setSubmitting] = useState(false);

  // inline edit (tolerance / interval / enabled)
  const [editingId, setEditingId] = useState<string | null>(null);
  const [draft, setDraft] = useState<EditDraft>({
    tolerance: 'moderate',
    interval_hours: '3',
    enabled: true,
  });
  const [editError, setEditError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    setListError(null);
    setLoading(true);
    try {
      const next = await endpoints.topics.list();
      setTopics(next);
    } catch (e) {
      const message = e instanceof ApiError ? e.message : 'Could not load topics.';
      setListError(message);
      pushToast(message, 'error');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  // summaries for the picked topic. The pick handler and handleDelete already
  // clear summaries/error synchronously, so no reset is needed here.
  useEffect(() => {
    if (selectedId === null) {
      return;
    }
    let cancelled = false;
    setSummariesLoading(true);
    setSummariesError(null);
    endpoints
      .topics.summaries(selectedId)
      .then((rows) => {
        if (!cancelled) setSummaries(rows);
      })
      .catch((e: unknown) => {
        if (cancelled) return;
        const message = e instanceof ApiError ? e.message : 'Could not load summaries.';
        setSummariesError(message);
        pushToast(message, 'error');
      })
      .finally(() => {
        if (!cancelled) setSummariesLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedId]);

  async function handleCreate(e: FormEvent) {
    e.preventDefault();
    const errs: Record<string, string> = {};
    const trimmedName = name.trim();
    const trimmedQuery = query.trim();
    if (!trimmedName) errs.name = 'Give the topic a name.';
    if (!trimmedQuery) errs.query = 'Give the topic a search query.';
    const parsedInterval = parseInterval(intervalHours);
    if (parsedInterval === null) {
      errs.interval = 'Interval must be a whole number of hours, 1–720.';
    }
    setFieldErrors(errs);
    if (Object.keys(errs).length > 0) return;

    setSubmitting(true);
    setApiError(null);
    try {
      const created = await endpoints.topics.create({
        name: trimmedName,
        query: trimmedQuery,
        tolerance,
        interval_hours: parsedInterval as number,
        enabled,
      });
      // created_at asc — new topics land at the end.
      setTopics((prev) => [...(prev ?? []), created]);
      setName('');
      setQuery('');
      setTolerance('moderate');
      setIntervalHours('3');
      setEnabled(true);
      setFieldErrors({});
      pushToast(`Added topic “${created.name}”.`);
    } catch (err) {
      const described = describeError(err);
      setApiError(described);
      pushToast(described.message, 'error');
    } finally {
      setSubmitting(false);
    }
  }

  async function handleToggleEnabled(topic: TopicRead) {
    try {
      const updated = await endpoints.topics.update(topic.id, { enabled: !topic.enabled });
      setTopics((prev) => (prev ?? []).map((t) => (t.id === updated.id ? updated : t)));
      pushToast(
        updated.enabled ? `“${updated.name}” enabled — due now.` : `“${updated.name}” paused.`,
      );
    } catch (e) {
      const message = e instanceof ApiError ? e.message : 'Could not update the topic.';
      setListError(message);
      pushToast(message, 'error');
    }
  }

  async function handleRun(topic: TopicRead) {
    setRunningId(topic.id);
    try {
      const result = await endpoints.topics.run(topic.id);
      setRunResults((prev) => ({ ...prev, [topic.id]: result }));
      pushToast(
        `Ran “${topic.name}”: ${result.stored} new, ${result.duplicates} duplicate${
          result.duplicates === 1 ? '' : 's'
        }, ${result.filtered} filtered.`,
      );
      // the run pushes next_run_at one interval out — refresh the row.
      await load();
    } catch (e) {
      const message = e instanceof ApiError ? e.message : 'Could not run the topic.';
      setListError(message);
      pushToast(message, 'error');
    } finally {
      setRunningId(null);
    }
  }

  function startEdit(topic: TopicRead) {
    setEditingId(topic.id);
    setDraft({
      tolerance: topic.tolerance,
      interval_hours: String(topic.interval_hours),
      enabled: topic.enabled,
    });
    setEditError(null);
  }

  async function handleSaveEdit(e: FormEvent) {
    e.preventDefault();
    if (!editingId) return;
    const parsedInterval = parseInterval(draft.interval_hours);
    if (parsedInterval === null) {
      setEditError('Interval must be a whole number of hours, 1–720.');
      return;
    }
    setSaving(true);
    setEditError(null);
    try {
      const updated = await endpoints.topics.update(editingId, {
        tolerance: draft.tolerance,
        interval_hours: parsedInterval,
        enabled: draft.enabled,
      });
      setTopics((prev) => (prev ?? []).map((t) => (t.id === updated.id ? updated : t)));
      setEditingId(null);
      pushToast(`Saved “${updated.name}”.`);
    } catch (err) {
      const described = describeError(err);
      setEditError(described.message);
      pushToast(described.message, 'error');
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete(id: string) {
    setConfirmDelete(null);
    const target = topics?.find((t) => t.id === id);
    try {
      await endpoints.topics.remove(id);
      setTopics((prev) => (prev ?? []).filter((t) => t.id !== id));
      if (selectedId === id) {
        setSelectedId(null);
        setSummaries(null);
      }
      setRunResults((prev) => {
        if (!(id in prev)) return prev;
        const next = { ...prev };
        delete next[id];
        return next;
      });
      pushToast(`Deleted “${target?.name ?? 'topic'}”.`);
    } catch (e) {
      const message = e instanceof ApiError ? e.message : 'Could not delete the topic.';
      setListError(message);
      pushToast(message, 'error');
    }
  }

  function pick(topic: TopicRead) {
    setSelectedId((prev) => (prev === topic.id ? null : topic.id));
    // clear the previous topic's summaries immediately so they never flash
    setSummaries(null);
    setSummariesError(null);
  }

  const selected = topics?.find((t) => t.id === selectedId) ?? null;

  return (
    <section className="section">
      <div className="section-head">
        <div>
          <div className="section-kicker">Watching</div>
          <h1 className="section-title">Topics</h1>
        </div>
        <p className="section-sub">Scheduled searches; summaries land here.</p>
      </div>
      <div className="section-body">
        <div className="grid-2 split">
          <div className="card">
            <div className="notif-group-title">Topics</div>
            {listError && (
              <div className="form-error" role="alert">
                {listError}
              </div>
            )}
            {loading ? (
              <Skeleton rows={4} />
            ) : topics === null ? (
              <p className="empty-note">Loading…</p>
            ) : topics.length === 0 ? (
              <p className="empty-note">No topics yet — create one on the right.</p>
            ) : (
              <div className="stagger topic-list">
                {topics.map((topic) => (
                  <div className="topic-row-wrap" key={topic.id}>
                    <div className={`topic-row${selectedId === topic.id ? ' is-selected' : ''}`}>
                      <button
                        type="button"
                        className="topic-pick"
                        aria-pressed={selectedId === topic.id}
                        onClick={() => pick(topic)}
                      >
                        <span className="topic-name">{topic.name}</span>
                        <span className="topic-query">{topic.query}</span>
                      </button>
                      <span className={`topic-tolerance is-${topic.tolerance}`}>
                        {topic.tolerance}
                      </span>
                      <span className="topic-meta">every {topic.interval_hours} h</span>
                      <label className="topic-enabled">
                        <input
                          type="checkbox"
                          checked={topic.enabled}
                          aria-label={`${topic.enabled ? 'Disable' : 'Enable'} ${topic.name}`}
                          onChange={() => void handleToggleEnabled(topic)}
                        />
                        {topic.enabled ? 'On' : 'Off'}
                      </label>
                      <span className="topic-meta topic-next">{formatWhen(topic.next_run_at)}</span>
                    </div>
                    {runResults[topic.id] !== undefined && (
                      <div className="topic-run-note" role="status">
                        Searched {runResults[topic.id].searched} · stored{' '}
                        {runResults[topic.id].stored} · {runResults[topic.id].duplicates}{' '}
                        duplicates · {runResults[topic.id].filtered} filtered
                      </div>
                    )}
                    <div className="topic-actions">
                      <button
                        type="button"
                        className="btn btn-primary btn-sm"
                        onClick={() => void handleRun(topic)}
                        disabled={runningId === topic.id}
                      >
                        {runningId === topic.id ? 'Running…' : 'Run now'}
                      </button>
                      <button
                        type="button"
                        className="btn btn-ghost btn-sm"
                        onClick={() => startEdit(topic)}
                      >
                        Edit
                      </button>
                      <button
                        type="button"
                        className="btn btn-ghost btn-sm"
                        onClick={() => setConfirmDelete(topic.id)}
                      >
                        Delete
                      </button>
                    </div>
                    {editingId === topic.id && (
                      <form className="topic-edit" onSubmit={handleSaveEdit} noValidate>
                        {editError && (
                          <div className="form-error" role="alert">
                            {editError}
                          </div>
                        )}
                        <div className="field">
                          <label className="field-label" htmlFor={`topic-tol-${topic.id}`}>
                            Tolerance
                          </label>
                          <select
                            id={`topic-tol-${topic.id}`}
                            value={draft.tolerance}
                            onChange={(e) =>
                              setDraft((d) => ({
                                ...d,
                                tolerance: e.target.value as TopicTolerance,
                              }))
                            }
                          >
                            {TOLERANCES.map((t) => (
                              <option key={t} value={t}>
                                {t}
                              </option>
                            ))}
                          </select>
                        </div>
                        <div className="field">
                          <label className="field-label" htmlFor={`topic-int-${topic.id}`}>
                            Interval (hours)
                          </label>
                          <input
                            id={`topic-int-${topic.id}`}
                            type="number"
                            min={1}
                            max={720}
                            step={1}
                            value={draft.interval_hours}
                            onChange={(e) =>
                              setDraft((d) => ({ ...d, interval_hours: e.target.value }))
                            }
                          />
                        </div>
                        <label className="topic-enabled">
                          <input
                            type="checkbox"
                            checked={draft.enabled}
                            onChange={(e) => setDraft((d) => ({ ...d, enabled: e.target.checked }))}
                          />
                          Enabled
                        </label>
                        <button type="submit" className="btn btn-primary btn-sm" disabled={saving}>
                          {saving ? 'Saving…' : 'Save'}
                        </button>
                        <button
                          type="button"
                          className="btn btn-ghost btn-sm"
                          onClick={() => setEditingId(null)}
                        >
                          Cancel
                        </button>
                      </form>
                    )}
                    {confirmDelete === topic.id && (
                      <div
                        className="form-error confirm"
                        role="alertdialog"
                        aria-label={`Delete ${topic.name}?`}
                      >
                        <span>Delete “{topic.name}”?</span>
                        <button
                          className="btn btn-ghost btn-sm"
                          onClick={() => setConfirmDelete(null)}
                        >
                          Cancel
                        </button>
                        <button
                          className="btn btn-accent btn-sm"
                          onClick={() => void handleDelete(topic.id)}
                        >
                          Delete
                        </button>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="stack">
            <div className="card">
              <form onSubmit={handleCreate} noValidate>
                <div className="notif-group-title">New topic</div>
                {apiError && (
                  <div className="form-error" role="alert">
                    <strong>{apiError.message}</strong>
                    {apiError.lines.length > 0 && (
                      <ul>
                        {apiError.lines.map((line) => (
                          <li key={line}>{line}</li>
                        ))}
                      </ul>
                    )}
                  </div>
                )}
                <div className="stack">
                  <div className="field">
                    <label className="field-label" htmlFor="topic-name">
                      Name
                    </label>
                    <input
                      id="topic-name"
                      type="text"
                      value={name}
                      onChange={(e) => setName(e.target.value)}
                      placeholder="e.g. Vaporwave releases"
                      maxLength={200}
                    />
                    {fieldErrors.name && <span className="field-error">{fieldErrors.name}</span>}
                  </div>
                  <div className="field">
                    <label className="field-label" htmlFor="topic-query">
                      Query
                    </label>
                    <input
                      id="topic-query"
                      type="text"
                      value={query}
                      onChange={(e) => setQuery(e.target.value)}
                      placeholder="e.g. vaporwave album release"
                      maxLength={500}
                    />
                    {fieldErrors.query && <span className="field-error">{fieldErrors.query}</span>}
                  </div>
                  <div className="field">
                    <label className="field-label" htmlFor="topic-tolerance">
                      Tolerance
                    </label>
                    <select
                      id="topic-tolerance"
                      value={tolerance}
                      onChange={(e) => setTolerance(e.target.value as TopicTolerance)}
                    >
                      {TOLERANCES.map((t) => (
                        <option key={t} value={t}>
                          {t}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="field">
                    <label className="field-label" htmlFor="topic-interval">
                      Interval (hours)
                    </label>
                    <input
                      id="topic-interval"
                      type="number"
                      min={1}
                      max={720}
                      step={1}
                      value={intervalHours}
                      onChange={(e) => setIntervalHours(e.target.value)}
                    />
                    {fieldErrors.interval && (
                      <span className="field-error">{fieldErrors.interval}</span>
                    )}
                  </div>
                  <label className="topic-enabled">
                    <input
                      type="checkbox"
                      checked={enabled}
                      onChange={(e) => setEnabled(e.target.checked)}
                    />
                    Enabled
                  </label>
                  <button type="submit" className="btn btn-primary" disabled={submitting}>
                    {submitting ? 'Adding…' : 'Add topic'}
                  </button>
                </div>
              </form>
            </div>

            <div className="card">
              <div className="notif-group-title">Summaries</div>
              {selected === null ? (
                <p className="empty-note">Pick a topic on the left to see its summaries.</p>
              ) : summariesLoading ? (
                <Skeleton rows={3} />
              ) : summariesError !== null ? (
                <div className="form-error" role="alert">
                  {summariesError}
                </div>
              ) : summaries === null ? (
                <p className="empty-note">Loading…</p>
              ) : summaries.length === 0 ? (
                <p className="empty-note">
                  No summaries yet for “{selected.name}” — run the topic to fetch some.
                </p>
              ) : (
                <div className="stagger">
                  {summaries.map((s) => (
                    <div className="topic-summary-row" key={s.id}>
                      <a className="topic-summary-title" href={s.link} target="_blank" rel="noreferrer">
                        {s.title}
                      </a>
                      <span className="topic-summary-source">{s.source}</span>
                      <span className={`topic-relevance${s.relevance >= 0.8 ? ' is-hot' : ''}`}>
                        {Math.round(s.relevance * 100)}%
                      </span>
                      <span className="topic-summary-time">{formatWhen(s.created_at)}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}