/**
 * App shell test: the keyed view wrapper in App.tsx is what drives the
 * view-enter entrance — navigating must remount it (a fresh node, not a
 * re-used one) so the CSS animation runs again for the incoming screen.
 *
 * The API layer is mocked at the module boundary (`./lib/api`).
 */
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import App from './App';

const { mockCalendar, mockPeople, mockRecipeList, mockShopList } = vi.hoisted(() => ({
  mockCalendar: vi.fn(),
  mockPeople: vi.fn(),
  mockRecipeList: vi.fn(),
  mockShopList: vi.fn(),
}));

vi.mock('./lib/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./lib/api')>();
  return {
    ...actual,
    endpoints: {
      ...actual.endpoints,
      calendar: mockCalendar,
      people: mockPeople,
      recipes: { ...actual.endpoints.recipes, list: mockRecipeList },
      shoppingList: { ...actual.endpoints.shoppingList, list: mockShopList },
    },
  };
});

beforeEach(() => {
  mockCalendar.mockResolvedValue([]);
  mockPeople.mockResolvedValue([]);
  mockRecipeList.mockResolvedValue([]);
  mockShopList.mockResolvedValue([]);
});

describe('App view transitions', () => {
  it('starts on the calendar and remounts the keyed .view-enter wrapper on nav', () => {
    const { container } = render(<App />);

    // Default view is the calendar; the wrapper sits directly inside <main>.
    expect(screen.getByRole('link', { name: /calendar/i }).className).toContain('active');
    const first = container.querySelector('main > .view-enter');
    expect(first).not.toBeNull();

    // Navigating swaps the key: React unmounts the old wrapper and mounts a
    // new one, which is what re-fires the view-in animation.
    fireEvent.click(screen.getByRole('link', { name: /recipes/i }));
    const second = container.querySelector('main > .view-enter');
    expect(second).not.toBeNull();
    expect(second).not.toBe(first);
    expect(screen.getByRole('link', { name: /recipes/i }).className).toContain('active');

    fireEvent.click(screen.getByRole('link', { name: /shopping list/i }));
    const third = container.querySelector('main > .view-enter');
    expect(third).not.toBeNull();
    expect(third).not.toBe(second);
    expect(screen.getByRole('link', { name: /shopping list/i }).className).toContain('active');
  });
});