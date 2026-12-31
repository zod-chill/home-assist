/**
 * Component tests for the shopping list view: rendering in API order with
 * done styling and formatted quantities, the done toggle, multi-select with
 * bulk delete, add-item (with 2-decimal rounding), confirm-delete, inline
 * edit, and the SMS sender's E.164 pre-flight plus its success result.
 *
 * The API layer is mocked at the module boundary (`../lib/api`).
 */
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, within } from '@testing-library/react';
import { ShoppingListScreen } from './ShoppingListScreen';
import type { ShoppingListItemRead } from '../lib/types';

const {
  mockList,
  mockAddItem,
  mockUpdateItem,
  mockRemoveItem,
  mockRemoveItems,
  mockToggleDone,
  mockSendSms,
} = vi.hoisted(() => ({
  mockList: vi.fn(),
  mockAddItem: vi.fn(),
  mockUpdateItem: vi.fn(),
  mockRemoveItem: vi.fn(),
  mockRemoveItems: vi.fn(),
  mockToggleDone: vi.fn(),
  mockSendSms: vi.fn(),
}));

vi.mock('../lib/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../lib/api')>();
  return {
    ...actual,
    endpoints: {
      ...actual.endpoints,
      shoppingList: {
        ...actual.endpoints.shoppingList,
        list: mockList,
        addItem: mockAddItem,
        updateItem: mockUpdateItem,
        removeItem: mockRemoveItem,
        removeItems: mockRemoveItems,
        toggleDone: mockToggleDone,
        sendSms: mockSendSms,
      },
    },
  };
});

function item(over: Partial<ShoppingListItemRead> = {}): ShoppingListItemRead {
  return {
    id: 's-1',
    name: 'Cranberries',
    quantity: 12,
    unit: 'oz',
    done: false,
    created_at: '2026-12-22T09:00:00Z',
    ...over,
  };
}

let items: ShoppingListItemRead[] = [];

beforeEach(() => {
  mockList.mockReset();
  mockAddItem.mockReset();
  mockUpdateItem.mockReset();
  mockRemoveItem.mockReset();
  mockRemoveItems.mockReset();
  mockToggleDone.mockReset();
  mockSendSms.mockReset();
  items = [
    item(),
    item({ id: 's-2', name: 'Sourdough', quantity: null, unit: null, done: true }),
  ];
  mockList.mockImplementation(() => Promise.resolve([...items]));
});

describe('ShoppingListScreen', () => {
  it('renders items in API order with done styling and as-returned quantities', async () => {
    render(<ShoppingListScreen />);
    await vi.waitFor(() => {
      expect(screen.getByText('Cranberries')).toBeInTheDocument();
    });

    // Quantity + unit render exactly as returned; null quantity renders nothing.
    expect(screen.getByText('12 oz')).toBeInTheDocument();
    expect(screen.queryByText('null')).not.toBeInTheDocument();

    // The done item's checkbox is checked and its row carries the done class.
    const doneBox = screen.getByLabelText('Uncheck Sourdough');
    expect(doneBox).toBeChecked();
    expect(doneBox.closest('.shop-item')).toHaveClass('done');

    // The header select-all box comes first; each row has its select box
    // before the done box.
    const boxes = screen.getAllByRole('checkbox');
    expect(boxes[0]).toHaveAttribute('aria-label', 'Select all items');
    expect(boxes[1]).toBe(screen.getByLabelText('Select Cranberries'));
    expect(boxes[2]).toBe(screen.getByLabelText('Check Cranberries'));
    expect(boxes[3]).toBe(screen.getByLabelText('Select Sourdough'));
    expect(boxes[4]).toBe(doneBox);
  });

  it('uses the two-column split layout container for the shopping layout', async () => {
    const { container } = render(<ShoppingListScreen />);
    await vi.waitFor(() => {
      expect(screen.getByText('Cranberries')).toBeInTheDocument();
    });

    const layout = container.querySelector('.section-body .grid-2.split');
    expect(layout).not.toBeNull();
    expect(layout).toHaveClass('grid-2', 'split');
  });

  it('toggles done through the items/{id}/done endpoint', async () => {
    mockToggleDone.mockImplementation((id: string) => {
      items = items.map((it) => (it.id === id ? { ...it, done: !it.done } : it));
      return Promise.resolve(items.find((it) => it.id === id)!);
    });
    render(<ShoppingListScreen />);
    await vi.waitFor(() => {
      expect(screen.getByLabelText('Check Cranberries')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByLabelText('Check Cranberries'));
    await vi.waitFor(() => {
      expect(mockToggleDone).toHaveBeenCalledWith('s-1');
    });
    await vi.waitFor(() => {
      expect(screen.getByLabelText('Uncheck Cranberries')).toBeInTheDocument();
    });
  });

  it('adds an item with name, quantity and unit', async () => {
    mockAddItem.mockImplementation((payload: { name: string; quantity?: number | null; unit?: string | null }) => {
      const created = item({
        id: 's-new',
        name: payload.name,
        quantity: payload.quantity ?? null,
        unit: payload.unit ?? null,
      });
      items.push(created);
      return Promise.resolve(created);
    });
    render(<ShoppingListScreen />);
    await vi.waitFor(() => {
      expect(screen.getByText('Cranberries')).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Oat milk' } });
    fireEvent.change(screen.getByLabelText('Quantity'), { target: { value: '2' } });
    fireEvent.change(screen.getByLabelText('Unit'), { target: { value: 'carton' } });
    fireEvent.click(screen.getByRole('button', { name: 'Add item' }));

    await vi.waitFor(() => {
      expect(mockAddItem).toHaveBeenCalledWith({ name: 'Oat milk', quantity: 2, unit: 'carton' });
    });
    await vi.waitFor(() => {
      expect(screen.getByText('Oat milk')).toBeInTheDocument();
    });
  });

  it('blocks an empty item name without calling the API', async () => {
    render(<ShoppingListScreen />);
    await vi.waitFor(() => {
      expect(screen.getByText('Cranberries')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: 'Add item' }));
    expect(screen.getByText('Give the item a name.')).toBeInTheDocument();
    expect(mockAddItem).not.toHaveBeenCalled();
  });

  it('deletes an item after confirmation', async () => {
    mockRemoveItem.mockImplementation((id: string) => {
      items = items.filter((it) => it.id !== id);
      return Promise.resolve(undefined);
    });
    render(<ShoppingListScreen />);
    await vi.waitFor(() => {
      expect(screen.getByText('Cranberries')).toBeInTheDocument();
    });

    const row = screen.getByText('Cranberries').closest('.shop-item') as HTMLElement;
    fireEvent.click(within(row).getByRole('button', { name: 'Delete' }));
    const dialog = screen.getByRole('alertdialog');
    fireEvent.click(within(dialog).getByRole('button', { name: 'Delete' }));

    await vi.waitFor(() => {
      expect(mockRemoveItem).toHaveBeenCalledWith('s-1');
    });
    await vi.waitFor(() => {
      expect(screen.queryByText('Cranberries')).not.toBeInTheDocument();
    });
  });

  it('deletes the selected items through the bulk endpoint and refreshes the list', async () => {
    mockRemoveItems.mockImplementation((ids: string[]) => {
      items = items.filter((it) => !ids.includes(it.id));
      return Promise.resolve(undefined);
    });
    render(<ShoppingListScreen />);
    await vi.waitFor(() => {
      expect(screen.getByText('Cranberries')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByLabelText('Select Cranberries'));
    fireEvent.click(screen.getByLabelText('Select Sourdough'));
    expect(screen.getByRole('button', { name: 'Delete selected (2)' })).toBeInTheDocument();

    const listCallsBefore = mockList.mock.calls.length;
    fireEvent.click(screen.getByRole('button', { name: 'Delete selected (2)' }));

    await vi.waitFor(() => {
      expect(mockRemoveItems).toHaveBeenCalledWith(['s-1', 's-2']);
    });
    // the list is refreshed after the bulk delete
    await vi.waitFor(() => {
      expect(mockList.mock.calls.length).toBe(listCallsBefore + 1);
    });
    await vi.waitFor(() => {
      expect(screen.queryByText('Cranberries')).not.toBeInTheDocument();
      expect(screen.queryByText('Sourdough')).not.toBeInTheDocument();
      expect(screen.queryByRole('button', { name: /Delete selected/ })).not.toBeInTheDocument();
    });
  });

  it('select-all toggles every item on and off', async () => {
    render(<ShoppingListScreen />);
    await vi.waitFor(() => {
      expect(screen.getByText('Cranberries')).toBeInTheDocument();
    });

    const selectAll = screen.getByLabelText('Select all items');
    fireEvent.click(selectAll);
    expect(screen.getByLabelText('Deselect Cranberries')).toBeChecked();
    expect(screen.getByLabelText('Deselect Sourdough')).toBeChecked();
    expect(screen.getByRole('button', { name: 'Delete selected (2)' })).toBeInTheDocument();

    // partial selection shows the indeterminate state
    fireEvent.click(screen.getByLabelText('Deselect Sourdough'));
    expect((selectAll as HTMLInputElement).indeterminate).toBe(true);

    fireEvent.click(selectAll);
    expect(screen.getByLabelText('Deselect Cranberries')).toBeChecked();
    fireEvent.click(selectAll);
    expect(screen.getByLabelText('Select Cranberries')).not.toBeChecked();
    expect(screen.getByLabelText('Select Sourdough')).not.toBeChecked();
    expect(screen.queryByRole('button', { name: /Delete selected/ })).not.toBeInTheDocument();
  });

  it('rounds a 3-decimal quantity to 2 before the add-item API call', async () => {
    mockAddItem.mockImplementation((payload: { name: string; quantity?: number | null; unit?: string | null }) => {
      const created = item({
        id: 's-new',
        name: payload.name,
        quantity: payload.quantity ?? null,
        unit: payload.unit ?? null,
      });
      items.push(created);
      return Promise.resolve(created);
    });
    render(<ShoppingListScreen />);
    await vi.waitFor(() => {
      expect(screen.getByText('Cranberries')).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Flour' } });
    fireEvent.change(screen.getByLabelText('Quantity'), { target: { value: '1.234' } });
    fireEvent.click(screen.getByRole('button', { name: 'Add item' }));

    await vi.waitFor(() => {
      expect(mockAddItem).toHaveBeenCalledWith({ name: 'Flour', quantity: 1.23, unit: null });
    });
  });

  it('rounds a 3-decimal quantity to 2 before the edit API call', async () => {
    mockUpdateItem.mockImplementation(
      (id: string, payload: { name?: string; quantity?: number | null; unit?: string | null }) => {
        const updated = item({ id, name: payload.name ?? '', quantity: payload.quantity ?? null, unit: payload.unit ?? null });
        items = items.map((it) => (it.id === id ? updated : it));
        return Promise.resolve(updated);
      },
    );
    render(<ShoppingListScreen />);
    await vi.waitFor(() => {
      expect(screen.getByText('Cranberries')).toBeInTheDocument();
    });

    const row = screen.getByText('Cranberries').closest('.shop-item') as HTMLElement;
    fireEvent.click(within(row).getByRole('button', { name: 'Edit' }));
    fireEvent.change(screen.getByLabelText('Edit quantity for Cranberries'), {
      target: { value: '2.567' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));

    await vi.waitFor(() => {
      expect(mockUpdateItem).toHaveBeenCalledWith('s-1', {
        name: 'Cranberries',
        quantity: 2.57,
        unit: 'oz',
      });
    });
  });

  it('formats displayed quantities with at most 2 decimals and trimmed zeros', async () => {
    items = [
      item({ id: 's-a', name: 'Whole', quantity: 3, unit: 'kg' }),
      item({ id: 's-b', name: 'Half', quantity: 1.75, unit: 'L' }),
      item({ id: 's-c', name: 'Trace', quantity: 0.46, unit: 'oz' }),
      item({ id: 's-d', name: 'Legacy', quantity: 1.234, unit: null }),
    ];
    render(<ShoppingListScreen />);
    await vi.waitFor(() => {
      expect(screen.getByText('Whole')).toBeInTheDocument();
    });

    expect(screen.getByText('3 kg')).toBeInTheDocument();
    expect(screen.getByText('1.75 L')).toBeInTheDocument();
    expect(screen.getByText('0.46 oz')).toBeInTheDocument();
    expect(screen.getByText('1.23')).toBeInTheDocument();
  });

  it('edits an item inline via PATCH', async () => {
    mockUpdateItem.mockImplementation(
      (id: string, payload: { name?: string; quantity?: number | null; unit?: string | null }) => {
        const updated = item({ id, name: payload.name ?? '', quantity: payload.quantity ?? null, unit: payload.unit ?? null });
        items = items.map((it) => (it.id === id ? updated : it));
        return Promise.resolve(updated);
      },
    );
    render(<ShoppingListScreen />);
    await vi.waitFor(() => {
      expect(screen.getByText('Cranberries')).toBeInTheDocument();
    });

    const row = screen.getByText('Cranberries').closest('.shop-item') as HTMLElement;
    fireEvent.click(within(row).getByRole('button', { name: 'Edit' }));
    fireEvent.change(screen.getByLabelText('Edit name for Cranberries'), {
      target: { value: 'Fresh cranberries' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Save' }));

    await vi.waitFor(() => {
      expect(mockUpdateItem).toHaveBeenCalledWith('s-1', {
        name: 'Fresh cranberries',
        quantity: 12,
        unit: 'oz',
      });
    });
    await vi.waitFor(() => {
      expect(screen.getByText('Fresh cranberries')).toBeInTheDocument();
    });
  });

  it('rejects an invalid phone number without calling the SMS endpoint', async () => {
    render(<ShoppingListScreen />);
    await vi.waitFor(() => {
      expect(screen.getByText('Cranberries')).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText('Phone number'), {
      target: { value: '12015550123' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'SMS my list' }));

    expect(screen.getByText('Use E.164 format, e.g. +12015550123.')).toBeInTheDocument();
    expect(mockSendSms).not.toHaveBeenCalled();
  });

  it('shows the sent result after a successful SMS', async () => {
    mockSendSms.mockResolvedValue({
      sent: true,
      recipient: '+12015550123',
      body: 'Milk ×2, eggs ×12',
      error: null,
    });
    render(<ShoppingListScreen />);
    await vi.waitFor(() => {
      expect(screen.getByText('Cranberries')).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText('Phone number'), {
      target: { value: '+12015550123' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'SMS my list' }));

    await vi.waitFor(() => {
      expect(mockSendSms).toHaveBeenCalledWith('+12015550123');
    });
    await vi.waitFor(() => {
      expect(
        screen.getByText(/Sent to \+12015550123 — Milk ×2, eggs ×12/),
      ).toBeInTheDocument();
    });
  });

  it('shows the failure result when the SMS is not sent', async () => {
    mockSendSms.mockResolvedValue({
      sent: false,
      recipient: '+12015550123',
      body: '',
      error: 'Twilio rejected the message.',
    });
    render(<ShoppingListScreen />);
    await vi.waitFor(() => {
      expect(screen.getByText('Cranberries')).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText('Phone number'), {
      target: { value: '+12015550123' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'SMS my list' }));

    await vi.waitFor(() => {
      expect(
        screen.getByText(/Not sent to \+12015550123 — Twilio rejected the message\./),
      ).toBeInTheDocument();
    });
  });
});