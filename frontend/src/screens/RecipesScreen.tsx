/**
 * Recipes view — a full-width grid of square recipe cards backed by
 * `GET|POST|PATCH|DELETE /api/v1/recipes` and
 * `POST /api/v1/shopping-list/add-recipe-ingredients`.
 *
 * Clicking a card opens the recipe's detail in a portal modal outside the
 * keyed view wrapper (stored-image thumbnail or initial placeholder, a
 * direction-step slideshow, ingredient rows). Editing is inline: the PATCH
 * payload always carries the whole ingredient set because the backend
 * replaces it wholesale. Deleting asks for confirmation first. "Add to
 * shopping list" scales the ingredients by a servings count and confirms
 * with the returned list length; the success also pings the refresh bus so
 * the shopping screen refetches. The add-from-link form lives in a toolbar
 * action that opens it in a portal modal outside the keyed view wrapper.
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import { createPortal } from 'react-dom';
import { Plus } from 'lucide-react';
import { ApiError, endpoints } from '../lib/api';
import { formatDateTime } from '../lib/calendar';
import { notifyRefresh, subscribeRefresh } from '../lib/refresh';
import type { RecipeRead } from '../lib/types';
import { Skeleton } from '../components/Skeleton';
import { pushToast } from '../components/toastStore';

/** Flatten a thrown error into a headline plus optional detail lines. */
function describeError(err: unknown): { message: string; lines: string[] } {
  if (err instanceof ApiError) {
    const details = err.details;
    if (details && Array.isArray(details.errors)) {
      const lines = details.errors.filter((x): x is string => typeof x === 'string');
      return { message: err.message, lines };
    }
    // 502 upstream-error carries {stage, url} — surface both.
    const lines: string[] = [];
    if (details && typeof details.stage === 'string') lines.push(`stage: ${details.stage}`);
    if (details && typeof details.url === 'string') lines.push(details.url);
    return { message: err.message, lines };
  }
  return { message: 'Something went wrong.', lines: [] };
}

/** One editable ingredient row in the inline edit form. */
interface IngDraft {
  name: string;
  quantity: string;
  unit: string;
}

function ingredientToDraft(ing: RecipeRead['ingredients'][number]): IngDraft {
  return {
    name: ing.name,
    quantity: ing.quantity === null ? '' : String(ing.quantity),
    unit: ing.unit ?? '',
  };
}

export function RecipesScreen() {
  const [recipes, setRecipes] = useState<RecipeRead[] | null>(null);
  const [listError, setListError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState<string | null>(null);
  // detail-modal slideshow position into the selected recipe's direction steps
  const [stepIndex, setStepIndex] = useState(0);

  // add-from-link form — lives in the toolbar-action modal, always mounted
  const [addOpen, setAddOpen] = useState(false);
  const [url, setUrl] = useState('');
  const [urlError, setUrlError] = useState<{ message: string; lines: string[] } | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const urlInputRef = useRef<HTMLInputElement>(null);

  // inline edit of the selected recipe
  const [editing, setEditing] = useState(false);
  const [editTitle, setEditTitle] = useState('');
  const [editServings, setEditServings] = useState('');
  const [editIngredients, setEditIngredients] = useState<IngDraft[]>([]);
  const [editError, setEditError] = useState<{ message: string; lines: string[] } | null>(null);
  const [editFieldError, setEditFieldError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  // add-to-shopping-list
  const [listServings, setListServings] = useState('1');
  const [listNote, setListNote] = useState<string | null>(null);
  const [addToListError, setAddToListError] = useState<string | null>(null);
  const [addingToList, setAddingToList] = useState(false);
  const [quickAddId, setQuickAddId] = useState<string | null>(null);

  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setListError(null);
    setLoading(true);
    try {
      setRecipes(await endpoints.recipes.list());
    } catch (e) {
      const message = e instanceof ApiError ? e.message : 'Could not load recipes.';
      setListError(message);
      pushToast(message, 'error');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => subscribeRefresh(() => void load()), [load]);

  // the modal form is always mounted; focus the link input when it opens
  useEffect(() => {
    if (addOpen) urlInputRef.current?.focus();
  }, [addOpen]);

  useEffect(() => {
    if (!addOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setAddOpen(false);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [addOpen]);

  const selected = recipes?.find((r) => r.id === selectedId) ?? null;

  // Directions are stored newline-joined; blank/whitespace-only lines are dropped
  // and the stored order is kept — numbering is presentation only.
  const steps = selected
    ? selected.directions
        .split('\n')
        .map((line) => line.trim())
        .filter((line) => line !== '')
    : [];

  function selectRecipe(id: string) {
    setSelectedId(id);
    setConfirmDelete(null);
    setEditing(false);
    setStepIndex(0);
    setListNote(null);
    setListError(null);
    const recipe = recipes?.find((r) => r.id === id);
    setListServings(recipe && recipe.servings >= 1 ? String(recipe.servings) : '1');
  }

  // Closing the detail modal wipes every piece of per-recipe state so the
  // next open starts clean — step index, inline edit, delete confirm, and
  // the add-to-list note/error.
  const closeDetail = useCallback(() => {
    setSelectedId(null);
    setEditing(false);
    setConfirmDelete(null);
    setStepIndex(0);
    setListNote(null);
    setAddToListError(null);
  }, []);

  // the detail modal is portal-rendered; Escape closes it and wipes its state
  useEffect(() => {
    if (selected === null) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') closeDetail();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [selected, closeDetail]);

  async function handleAddFromLink(e: FormEvent) {
    e.preventDefault();
    const trimmed = url.trim();
    if (!trimmed) {
      setUrlError({ message: 'Paste a recipe link first.', lines: [] });
      return;
    }
    setSubmitting(true);
    setUrlError(null);
    try {
      const created = await endpoints.recipes.fromUrl(trimmed);
      setRecipes((prev) => [created, ...(prev ?? [])]);
      setUrl('');
      setAddOpen(false);
      selectRecipe(created.id);
      pushToast(`Added “${created.title}” to your recipes.`);
    } catch (err) {
      const described = describeError(err);
      setUrlError(described);
      pushToast(described.message, 'error');
    } finally {
      setSubmitting(false);
    }
  }

  function startEdit() {
    if (!selected) return;
    setEditTitle(selected.title);
    setEditServings(String(selected.servings));
    setEditIngredients(selected.ingredients.map(ingredientToDraft));
    setEditError(null);
    setEditFieldError(null);
    setEditing(true);
  }

  function updateDraft(index: number, patch: Partial<IngDraft>) {
    setEditIngredients((prev) => prev.map((row, i) => (i === index ? { ...row, ...patch } : row)));
  }

  async function handleSaveEdit(e: FormEvent) {
    e.preventDefault();
    if (!selected) return;
    const title = editTitle.trim();
    if (!title) {
      setEditFieldError('Give the recipe a title.');
      return;
    }
    const servings = Number(editServings);
    if (!Number.isInteger(servings) || servings < 1) {
      setEditFieldError('Servings must be a whole number of at least 1.');
      return;
    }
    const rows = editIngredients
      .filter((row) => row.name.trim() !== '')
      .map((row) => ({
        name: row.name.trim(),
        quantity: row.quantity.trim() === '' ? null : Number(row.quantity),
        unit: row.unit.trim() === '' ? null : row.unit.trim(),
      }));
    if (rows.some((row) => row.quantity !== null && !Number.isFinite(row.quantity))) {
      setEditFieldError('Ingredient quantities must be numbers.');
      return;
    }
    setEditFieldError(null);
    setSaving(true);
    setEditError(null);
    try {
      const updated = await endpoints.recipes.update(selected.id, {
        title,
        servings,
        ingredients: rows,
      });
      setRecipes((prev) => (prev ?? []).map((r) => (r.id === updated.id ? updated : r)));
      setEditing(false);
      pushToast(`Saved “${updated.title}”.`);
    } catch (err) {
      const described = describeError(err);
      setEditError(described);
      pushToast(described.message, 'error');
    } finally {
      setSaving(false);
    }
  }

  async function handleDelete(id: string) {
    setConfirmDelete(null);
    try {
      await endpoints.recipes.remove(id);
      setRecipes((prev) => (prev ?? []).filter((r) => r.id !== id));
      if (selectedId === id) {
        setSelectedId(null);
        setEditing(false);
        setStepIndex(0);
      }
      notifyRefresh();
      pushToast('Recipe deleted.');
    } catch (e) {
      const message = e instanceof ApiError ? e.message : 'Could not delete the recipe.';
      setListError(message);
      pushToast(message, 'error');
    }
  }

  async function handleQuickAdd(id: string) {
    setQuickAddId(id);
    try {
      await endpoints.shoppingList.addRecipeIngredients(id, 1);
      notifyRefresh();
      pushToast('Added to the shopping list.');
    } catch {
      // Quick add is silent; the modal path surfaces errors.
    } finally {
      setQuickAddId(null);
    }
  }

  async function handleAddToList() {
    if (!selected) return;
    const servings = Number(listServings);
    if (!Number.isInteger(servings) || servings < 1) {
      setAddToListError('Servings must be a whole number of at least 1.');
      return;
    }
    setAddingToList(true);
    setAddToListError(null);
    setListNote(null);
    try {
      const list = await endpoints.shoppingList.addRecipeIngredients(selected.id, servings);
      setListNote(`Added to the shopping list — ${list.length} items on it now.`);
      notifyRefresh();
      pushToast(`Added to the shopping list — ${list.length} items on it now.`);
    } catch (err) {
      const message = describeError(err).message;
      setAddToListError(message);
      pushToast(message, 'error');
    } finally {
      setAddingToList(false);
    }
  }

  return (
    <section className="section">
      <div className="section-head">
        <div>
          <div className="section-kicker">Kitchen</div>
          <h1 className="section-title">Recipes</h1>
        </div>
        <p className="section-sub">Saved links, scaled into grocery runs.</p>
        <button
          type="button"
          className="btn btn-primary btn-sm section-add"
          aria-expanded={addOpen}
          aria-controls="recipe-add-modal"
          onClick={() => {
            setAddOpen((v) => !v);
            setUrlError(null);
          }}
        >
          <Plus size={15} aria-hidden="true" />
          Add recipe
        </button>
      </div>
      <div className="section-body">
        <div className="stack">
          {listError && (
            <div className="form-error" role="alert">
              {listError}
            </div>
          )}
          {loading ? (
            <Skeleton rows={6} className="skeleton-grid" />
          ) : recipes === null ? (
            <p className="empty-note">Loading…</p>
          ) : recipes.length === 0 ? (
            <p className="empty-note">No recipes yet — add one with “Add from link”.</p>
          ) : (
            <div className="recipe-grid stagger">
              {recipes.map((r) => (
                <div className="recipe-cell" key={r.id}>
                  <button
                    type="button"
                    className={`recipe-row${selectedId === r.id ? ' active' : ''}`}
                    onClick={() => selectRecipe(r.id)}
                  >
                    {r.has_image ? (
                      <img
                        className="recipe-thumb"
                        src={endpoints.recipes.imageUrl(r.id)}
                        alt=""
                        loading="lazy"
                      />
                    ) : (
                      <span className="recipe-thumb-placeholder" aria-hidden="true">
                        {r.title.trim().charAt(0).toUpperCase()}
                      </span>
                    )}
                    <span className="recipe-card-title">{r.title}</span>
                    <span className="recipe-card-meta">
                      {r.servings} servings · {formatDateTime(r.created_at)}
                    </span>
                  </button>
                  <button
                    type="button"
                    className="recipe-card-action"
                    aria-label="Quick add to shopping list"
                    title="Add to shopping list"
                    disabled={quickAddId === r.id}
                    onClick={(e) => {
                      e.stopPropagation();
                      void handleQuickAdd(r.id);
                    }}
                  >
                    {quickAddId === r.id ? '…' : '+'}
                  </button>
                </div>
              ))}
            </div>
          )}

        </div>
      </div>
      {selected !== null &&
        createPortal(
          <div
            className="overlay recipe-detail-overlay"
            onClick={(e) => {
              if (e.target === e.currentTarget) closeDetail();
            }}
          >
            <div
              className="modal card recipe-detail-modal"
              role="dialog"
              aria-modal="true"
              aria-label={selected.title}
            >
              <div className="recipe-detail-head">
                <div className="recipe-head">
                  {selected.has_image ? (
                    <img
                      className="recipe-thumb recipe-thumb-detail"
                      src={endpoints.recipes.imageUrl(selected.id)}
                      alt=""
                    />
                  ) : (
                    <span
                      className="recipe-thumb-placeholder recipe-thumb-detail"
                      aria-hidden="true"
                    >
                      {selected.title.trim().charAt(0).toUpperCase()}
                    </span>
                  )}
                  <div className="recipe-head-text">
                    <h2 className="recipe-name">{selected.title}</h2>
                    <div className="recipe-meta">
                      <span>{selected.servings} servings</span>
                      <span>·</span>
                      <span>added {formatDateTime(selected.created_at)}</span>
                    </div>
                  </div>
                </div>
                <button
                  type="button"
                  className="btn btn-ghost btn-sm recipe-detail-close"
                  onClick={closeDetail}
                >
                  Close
                </button>
              </div>
              {selected.source_url && (
                <p className="url-pill">
                  <code>{selected.source_url}</code>
                </p>
              )}
              {steps.length > 0 && (
                <div className="recipe-slideshow">
                  <div className="recipe-slideshow-step" key={stepIndex}>
                    <span className="recipe-step-num" aria-hidden="true">
                      {stepIndex + 1}.
                    </span>
                    <p className="recipe-step-text">
                      {steps[Math.min(stepIndex, steps.length - 1)]}
                    </p>
                  </div>
                  <div className="recipe-slideshow-controls">
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm"
                      disabled={stepIndex === 0}
                      onClick={() => setStepIndex((i) => Math.max(0, i - 1))}
                    >
                      ← Prev
                    </button>
                    <span className="recipe-slideshow-indicator" role="status">
                      Step {stepIndex + 1} of {steps.length}
                    </span>
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm"
                      disabled={stepIndex >= steps.length - 1}
                      onClick={() => setStepIndex((i) => Math.min(steps.length - 1, i + 1))}
                    >
                      Next →
                    </button>
                  </div>
                </div>
              )}
              {editing ? (
                <form onSubmit={handleSaveEdit} noValidate className="stack">
                  {editError && (
                    <div className="form-error" role="alert">
                      <strong>{editError.message}</strong>
                      {editError.lines.length > 0 && (
                        <ul>
                          {editError.lines.map((line) => (
                            <li key={line}>{line}</li>
                          ))}
                        </ul>
                      )}
                    </div>
                  )}
                  <div className="field">
                    <label className="field-label" htmlFor="recipe-edit-title">
                      Title
                    </label>
                    <input
                      id="recipe-edit-title"
                      type="text"
                      value={editTitle}
                      onChange={(e) => setEditTitle(e.target.value)}
                      maxLength={200}
                    />
                  </div>
                  <div className="field">
                    <label className="field-label" htmlFor="recipe-edit-servings">
                      Servings
                    </label>
                    <input
                      id="recipe-edit-servings"
                      type="number"
                      min={1}
                      step={1}
                      value={editServings}
                      onChange={(e) => setEditServings(e.target.value)}
                    />
                    {editFieldError && <span className="field-error">{editFieldError}</span>}
                  </div>
                  <div className="field">
                    <span className="field-label">Ingredients</span>
                    {editIngredients.map((row, i) => (
                      <div className="ing-row" key={i}>
                        <input
                          className="ing-name"
                          type="text"
                          aria-label={`Ingredient ${i + 1} name`}
                          value={row.name}
                          onChange={(e) => updateDraft(i, { name: e.target.value })}
                          placeholder="Name"
                        />
                        <input
                          className="ing-qty"
                          type="text"
                          inputMode="decimal"
                          aria-label={`Ingredient ${i + 1} quantity`}
                          value={row.quantity}
                          onChange={(e) => updateDraft(i, { quantity: e.target.value })}
                          placeholder="Qty"
                        />
                        <input
                          className="ing-unit"
                          type="text"
                          aria-label={`Ingredient ${i + 1} unit`}
                          value={row.unit}
                          onChange={(e) => updateDraft(i, { unit: e.target.value })}
                          placeholder="Unit"
                        />
                        <button
                          type="button"
                          className="btn btn-ghost btn-sm"
                          aria-label={`Remove ingredient ${i + 1}`}
                          onClick={() =>
                            setEditIngredients((prev) => prev.filter((_, j) => j !== i))
                          }
                        >
                          Remove
                        </button>
                      </div>
                    ))}
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm"
                      onClick={() =>
                        setEditIngredients((prev) => [...prev, { name: '', quantity: '', unit: '' }])
                      }
                    >
                      + Add ingredient
                    </button>
                  </div>
                  <div className="linkdrop">
                    <button type="submit" className="btn btn-primary" disabled={saving}>
                      {saving ? 'Saving…' : 'Save changes'}
                    </button>
                    <button
                      type="button"
                      className="btn btn-ghost"
                      onClick={() => setEditing(false)}
                    >
                      Cancel
                    </button>
                  </div>
                </form>
              ) : (
                <div className="stack">
                  <div className="notif-group-title">Ingredients</div>
                  {selected.ingredients.length === 0 ? (
                    <p className="empty-note">No ingredients recorded.</p>
                  ) : (
                    selected.ingredients.map((ing) => (
                      <div className="shop-item" key={ing.id}>
                        <span className="item-label">{ing.name}</span>
                        <span className="item-note">
                          {[ing.quantity !== null ? String(ing.quantity) : null, ing.unit]
                            .filter((x) => x !== null && x !== '')
                            .join(' ')}
                        </span>
                      </div>
                    ))
                  )}
                  {confirmDelete === selected.id ? (
                    <div
                      className="form-error confirm"
                      role="alertdialog"
                      aria-label={`Delete ${selected.title}?`}
                    >
                      <span>
                        Delete “{selected.title}”? Its ingredients stay on any list already
                        built.
                      </span>
                      <button
                        className="btn btn-ghost btn-sm"
                        onClick={() => setConfirmDelete(null)}
                      >
                        Cancel
                      </button>
                      <button
                        className="btn btn-accent btn-sm"
                        onClick={() => void handleDelete(selected.id)}
                      >
                        Delete
                      </button>
                    </div>
                  ) : (
                    <div className="linkdrop">
                      <button type="button" className="btn btn-ghost btn-sm" onClick={startEdit}>
                        Edit
                      </button>
                      <button
                        type="button"
                        className="btn btn-ghost btn-sm"
                        onClick={() => setConfirmDelete(selected.id)}
                      >
                        Delete
                      </button>
                      <div className="field">
                        <label className="field-label" htmlFor="recipe-list-servings">
                          Servings for the list
                        </label>
                        <input
                          id="recipe-list-servings"
                          type="number"
                          min={1}
                          step={1}
                          value={listServings}
                          onChange={(e) => setListServings(e.target.value)}
                        />
                      </div>
                      <button
                        type="button"
                        className="btn btn-accent btn-sm"
                        disabled={addingToList}
                        onClick={() => void handleAddToList()}
                      >
                        {addingToList ? 'Adding…' : 'Add to shopping list'}
                      </button>
                    </div>
                  )}
                  {listNote && (
                    <div className="form-ok" role="status">
                      {listNote}
                    </div>
                  )}
                  {addToListError && (
                    <div className="form-error" role="alert">
                      {addToListError}
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>,
          document.body,
        )}
      {createPortal(
        <div
          id="recipe-add-modal"
          className={`overlay recipe-add-overlay${addOpen ? ' open' : ''}`}
          onClick={(e) => {
            if (e.target === e.currentTarget) setAddOpen(false);
          }}
        >
          <div
            className="modal card"
            role="dialog"
            aria-modal="true"
            aria-label="Add recipe from link"
          >
            <h2 className="modal-title">Add from link</h2>
            <form onSubmit={handleAddFromLink} noValidate className="stack">
              {urlError && (
                <div className="form-error" role="alert">
                  <strong>{urlError.message}</strong>
                  {urlError.lines.length > 0 && (
                    <ul>
                      {urlError.lines.map((line) => (
                        <li key={line}>{line}</li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
              <p className="section-sub">
                Paste a recipe URL — the page is extracted and saved as a recipe.
              </p>
              <div className="linkdrop">
                <input
                  ref={urlInputRef}
                  type="url"
                  aria-label="Recipe link"
                  value={url}
                  onChange={(e) => setUrl(e.target.value)}
                  placeholder="https://example.com/recipe"
                />
                <button type="submit" className="btn btn-primary" disabled={submitting}>
                  {submitting ? 'Adding…' : 'Add from link'}
                </button>
              </div>
            </form>
          </div>
        </div>,
        document.body,
      )}
    </section>
  );
}