/**
 * Shopping list view — the flat item list plus the add-item form and the
 * "SMS my list" sender, backed by `/api/v1/shopping-list`.
 *
 * Items render in API order (created_at ascending); the backend decides what
 * the SMS contains (unchecked items only), so the client never filters.
 * Quantity and unit render exactly as returned — either may be null. The
 * phone goes through an E.164 pre-flight before any request is made.
 */
import { useCallback, useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import { ApiError, endpoints } from '../lib/api';
import { isValidE164 } from '../lib/phone';
import type { ShoppingListItemRead } from '../lib/types';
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

/** Quantities carry at most 2 decimal places (task 13: `3`, `1.75`, `0.46`). */
function roundQty(value: number): number {
  return Math.round(value * 100) / 100;
}

/** "2 kg", "12 oz", or '' when nothing was recorded. */
function quantityLabel(item: ShoppingListItemRead): string {
  return [
    item.quantity !== null ? String(roundQty(item.quantity)) : null,
    item.unit,
  ]
    .filter((x) => x !== null && x !== '')
    .join(' ');
}

interface EditDraft {
  name: string;
  quantity: string;
  unit: string;
}

export function ShoppingListScreen() {
  const [items, setItems] = useState<ShoppingListItemRead[] | null>(null);
  const [listError, setListError] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState<string | null>(null);

  // multi-select
  const [selected, setSelected] = useState<ReadonlySet<string>>(new Set());
  const [deletingSelected, setDeletingSelected] = useState(false);
  const selectAllRef = useRef<HTMLInputElement>(null);

  // add-item form
  const [name, setName] = useState('');
  const [quantity, setQuantity] = useState('');
  const [unit, setUnit] = useState('');
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [apiError, setApiError] = useState<{ message: string; lines: string[] } | null>(null);
  const [submitting, setSubmitting] = useState(false);

  // inline edit
  const [editingId, setEditingId] = useState<string | null>(null);
  const [draft, setDraft] = useState<EditDraft>({ name: '', quantity: '', unit: '' });
  const [editError, setEditError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  // SMS
  const [phone, setPhone] = useState('');
  const [smsError, setSmsError] = useState<string | null>(null);
  const [smsResult, setSmsResult] = useState<string | null>(null);
  const [sending, setSending] = useState(false);

  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setListError(null);
    setLoading(true);
    try {
      const next = await endpoints.shoppingList.list();
      setItems(next);
      // drop selections whose items no longer exist
      setSelected((prev) => {
        const alive = new Set(next.map((item) => item.id));
        const kept = new Set([...prev].filter((id) => alive.has(id)));
        return kept.size === prev.size ? prev : kept;
      });
    } catch (e) {
      const message = e instanceof ApiError ? e.message : 'Could not load the shopping list.';
      setListError(message);
      pushToast(message, 'error');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  // partial selection shows the indeterminate state on the header checkbox
  useEffect(() => {
    if (selectAllRef.current) {
      selectAllRef.current.indeterminate =
        selected.size > 0 && selected.size < (items?.length ?? 0);
    }
  }, [selected, items]);

  async function handleToggle(id: string) {
    try {
      const updated = await endpoints.shoppingList.toggleDone(id);
      setItems((prev) => (prev ?? []).map((item) => (item.id === updated.id ? updated : item)));
      pushToast(updated.done ? `Checked off “${updated.name}”.` : `Unchecked “${updated.name}”.`);
    } catch (e) {
      const message = e instanceof ApiError ? e.message : 'Could not update the item.';
      setListError(message);
      pushToast(message, 'error');
    }
  }

  function toggleSelect(id: string) {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      return next;
    });
  }

  function toggleSelectAll() {
    setSelected((prev) =>
      items !== null && prev.size === items.length
        ? new Set()
        : new Set((items ?? []).map((item) => item.id)),
    );
  }

  async function handleDeleteSelected() {
    const ids = [...selected];
    if (ids.length === 0) return;
    setDeletingSelected(true);
    setListError(null);
    try {
      await endpoints.shoppingList.removeItems(ids);
      setSelected(new Set());
      await load();
      pushToast(`Deleted ${ids.length} item${ids.length === 1 ? '' : 's'}.`);
    } catch (e) {
      const message = e instanceof ApiError ? e.message : 'Could not delete the selected items.';
      setListError(message);
      pushToast(message, 'error');
    } finally {
      setDeletingSelected(false);
    }
  }

  async function handleAdd(e: FormEvent) {
    e.preventDefault();
    const errs: Record<string, string> = {};
    const trimmedName = name.trim();
    if (!trimmedName) errs.name = 'Give the item a name.';
    let parsedQty: number | null = null;
    if (quantity.trim() !== '') {
      parsedQty = roundQty(Number(quantity));
      if (!Number.isFinite(parsedQty) || parsedQty < 0) {
        errs.quantity = 'Quantity must be a number of at least 0.';
      }
    }
    setFieldErrors(errs);
    if (Object.keys(errs).length > 0) return;

    setSubmitting(true);
    setApiError(null);
    try {
      const created = await endpoints.shoppingList.addItem({
        name: trimmedName,
        quantity: parsedQty,
        unit: unit.trim() === '' ? null : unit.trim(),
      });
      // created_at asc — new items land at the end.
      setItems((prev) => [...(prev ?? []), created]);
      setName('');
      setQuantity('');
      setUnit('');
      setFieldErrors({});
      pushToast(`Added “${created.name}” to the list.`);
    } catch (err) {
      const described = describeError(err);
      setApiError(described);
      pushToast(described.message, 'error');
    } finally {
      setSubmitting(false);
    }
  }

  function startEdit(item: ShoppingListItemRead) {
    setEditingId(item.id);
    setDraft({
      name: item.name,
      quantity: item.quantity === null ? '' : String(item.quantity),
      unit: item.unit ?? '',
    });
    setEditError(null);
  }

  async function handleSaveEdit(e: FormEvent) {
    e.preventDefault();
    if (!editingId) return;
    const trimmedName = draft.name.trim();
    if (!trimmedName) {
      setEditError('Give the item a name.');
      return;
    }
    let parsedQty: number | null = null;
    if (draft.quantity.trim() !== '') {
      parsedQty = roundQty(Number(draft.quantity));
      if (!Number.isFinite(parsedQty) || parsedQty < 0) {
        setEditError('Quantity must be a number of at least 0.');
        return;
      }
    }
    setSaving(true);
    setEditError(null);
    try {
      const updated = await endpoints.shoppingList.updateItem(editingId, {
        name: trimmedName,
        quantity: parsedQty,
        unit: draft.unit.trim() === '' ? null : draft.unit.trim(),
      });
      setItems((prev) => (prev ?? []).map((item) => (item.id === updated.id ? updated : item)));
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
    const target = items?.find((item) => item.id === id);
    try {
      await endpoints.shoppingList.removeItem(id);
      setItems((prev) => (prev ?? []).filter((item) => item.id !== id));
      setSelected((prev) => {
        if (!prev.has(id)) return prev;
        const next = new Set(prev);
        next.delete(id);
        return next;
      });
      pushToast(`Deleted “${target?.name ?? 'item'}”.`);
    } catch (e) {
      const message = e instanceof ApiError ? e.message : 'Could not delete the item.';
      setListError(message);
      pushToast(message, 'error');
    }
  }

  async function handleSendSms(e: FormEvent) {
    e.preventDefault();
    const trimmed = phone.trim();
    if (!isValidE164(trimmed)) {
      setSmsError('Use E.164 format, e.g. +12015550123.');
      setSmsResult(null);
      return;
    }
    setSending(true);
    setSmsError(null);
    setSmsResult(null);
    try {
      const result = await endpoints.shoppingList.sendSms(trimmed);
      setSmsResult(
        result.sent
          ? `Sent to ${result.recipient} — ${result.body}`
          : `Not sent to ${result.recipient} — ${result.error ?? 'unknown error'}`,
      );
      pushToast(
        result.sent ? `SMS sent to ${result.recipient}.` : `SMS not sent — ${result.error ?? 'unknown error'}`,
        result.sent ? 'success' : 'error',
      );
    } catch (err) {
      const message = describeError(err).message;
      setSmsError(message);
      pushToast(message, 'error');
    } finally {
      setSending(false);
    }
  }

  return (
    <section className="section">
      <div className="section-head">
        <div>
          <div className="section-kicker">Groceries</div>
          <h1 className="section-title">Shopping list</h1>
        </div>
        <p className="section-sub">What the store needs, and who texts it.</p>
      </div>
      <div className="section-body">
        <div className="grid-2 split">
          <div className="card">
            <div className="notif-group-title">Items</div>
            {items !== null && items.length > 0 && (
              <div className="shop-item">
                <input
                  type="checkbox"
                  className="item-check"
                  ref={selectAllRef}
                  checked={selected.size === items.length}
                  aria-label="Select all items"
                  onChange={toggleSelectAll}
                />
                <span className="item-label">Select all</span>
                {selected.size > 0 && (
                  <button
                    type="button"
                    className="btn btn-ghost btn-sm"
                    onClick={() => void handleDeleteSelected()}
                    disabled={deletingSelected}
                  >
                    {deletingSelected ? 'Deleting…' : `Delete selected (${selected.size})`}
                  </button>
                )}
              </div>
            )}
            {listError && (
              <div className="form-error" role="alert">
                {listError}
              </div>
            )}
            {loading ? (
              <Skeleton rows={5} />
            ) : items === null ? (
              <p className="empty-note">Loading…</p>
            ) : items.length === 0 ? (
              <p className="empty-note">The list is empty — add something on the right.</p>
            ) : (
              <div className="stagger">
                {items.map((item) => (
                  <div key={item.id}>
                    {editingId === item.id ? (
                      <form onSubmit={handleSaveEdit} noValidate>
                        {editError && (
                          <div className="form-error" role="alert">
                            {editError}
                          </div>
                        )}
                        <div className="ing-row">
                          <input
                            className="ing-name"
                            type="text"
                            aria-label={`Edit name for ${item.name}`}
                            value={draft.name}
                            onChange={(e) => setDraft((d) => ({ ...d, name: e.target.value }))}
                          />
                          <input
                            className="ing-qty"
                            type="number"
                            step="0.01"
                            inputMode="decimal"
                            aria-label={`Edit quantity for ${item.name}`}
                            value={draft.quantity}
                            onChange={(e) => setDraft((d) => ({ ...d, quantity: e.target.value }))}
                            placeholder="Qty"
                          />
                          <input
                            className="ing-unit"
                            type="text"
                            aria-label={`Edit unit for ${item.name}`}
                            value={draft.unit}
                            onChange={(e) => setDraft((d) => ({ ...d, unit: e.target.value }))}
                            placeholder="Unit"
                          />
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
                        </div>
                      </form>
                    ) : (
                      <div className={`shop-item${item.done ? ' done' : ''}`}>
                        <input
                          type="checkbox"
                          className="item-check"
                          checked={selected.has(item.id)}
                          aria-label={`${selected.has(item.id) ? 'Deselect' : 'Select'} ${item.name}`}
                          onChange={() => toggleSelect(item.id)}
                        />
                        <input
                          type="checkbox"
                          className="item-check"
                          checked={item.done}
                          aria-label={`${item.done ? 'Uncheck' : 'Check'} ${item.name}`}
                          onChange={() => void handleToggle(item.id)}
                        />
                        <span className="item-label">{item.name}</span>
                        {quantityLabel(item) !== '' && (
                          <span className="item-note">{quantityLabel(item)}</span>
                        )}
                        <button
                          type="button"
                          className="btn btn-ghost btn-sm"
                          onClick={() => startEdit(item)}
                        >
                          Edit
                        </button>
                        <button
                          type="button"
                          className="btn btn-ghost btn-sm"
                          onClick={() => setConfirmDelete(item.id)}
                        >
                          Delete
                        </button>
                      </div>
                    )}
                    {confirmDelete === item.id && (
                      <div
                        className="form-error confirm"
                        role="alertdialog"
                        aria-label={`Delete ${item.name}?`}
                      >
                        <span>Delete “{item.name}”?</span>
                        <button
                          className="btn btn-ghost btn-sm"
                          onClick={() => setConfirmDelete(null)}
                        >
                          Cancel
                        </button>
                        <button
                          className="btn btn-accent btn-sm"
                          onClick={() => void handleDelete(item.id)}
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
              <form onSubmit={handleAdd} noValidate>
                <div className="notif-group-title">Add an item</div>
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
                    <label className="field-label" htmlFor="shop-name">
                      Name
                    </label>
                    <input
                      id="shop-name"
                      type="text"
                      value={name}
                      onChange={(e) => setName(e.target.value)}
                      placeholder="e.g. Cranberries"
                      maxLength={200}
                    />
                    {fieldErrors.name && <span className="field-error">{fieldErrors.name}</span>}
                  </div>
                  <div className="field">
                    <label className="field-label" htmlFor="shop-quantity">
                      Quantity
                    </label>
                    <input
                      id="shop-quantity"
                      type="number"
                      step="0.01"
                      inputMode="decimal"
                      value={quantity}
                      onChange={(e) => setQuantity(e.target.value)}
                      placeholder="Optional"
                    />
                    {fieldErrors.quantity && (
                      <span className="field-error">{fieldErrors.quantity}</span>
                    )}
                  </div>
                  <div className="field">
                    <label className="field-label" htmlFor="shop-unit">
                      Unit
                    </label>
                    <input
                      id="shop-unit"
                      type="text"
                      value={unit}
                      onChange={(e) => setUnit(e.target.value)}
                      placeholder="e.g. oz"
                      maxLength={40}
                    />
                  </div>
                  <button type="submit" className="btn btn-primary" disabled={submitting}>
                    {submitting ? 'Adding…' : 'Add item'}
                  </button>
                </div>
              </form>
            </div>

            <div className="card">
              <form onSubmit={handleSendSms} noValidate>
                <div className="notif-group-title">SMS my list</div>
                <p className="section-sub">
                  Sends the unchecked items to your number as one text.
                </p>
                {smsError && (
                  <div className="form-error" role="alert">
                    {smsError}
                  </div>
                )}
                {smsResult && (
                  <div className="form-ok" role="status">
                    {smsResult}
                  </div>
                )}
                <div className="field">
                  <label className="field-label" htmlFor="shop-phone">
                    Phone number
                  </label>
                  <input
                    id="shop-phone"
                    type="tel"
                    value={phone}
                    onChange={(e) => setPhone(e.target.value)}
                    placeholder="+12015550123"
                  />
                </div>
                <button type="submit" className="btn btn-accent" disabled={sending}>
                  {sending ? 'Sending…' : 'SMS my list'}
                </button>
              </form>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}