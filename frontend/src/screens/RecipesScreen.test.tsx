/**
 * Component tests for the recipes view: list/select detail-modal rendering,
 * thumbnail and placeholder cases, the direction-step slideshow, add-from-link
 * success and the 502 upstream-error case, inline edit PATCH, confirm-delete,
 * and add-to-shopping-list with the chosen servings.
 *
 * The API layer is mocked at the module boundary (`../lib/api`), matching the
 * notifications screen tests; the refresh bus is left real.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, within } from '@testing-library/react';
import { RecipesScreen } from './RecipesScreen';
import { ApiError } from '../lib/api';
import type { RecipeRead } from '../lib/types';

const {
  mockRecipeList,
  mockRecipeFromUrl,
  mockRecipeUpdate,
  mockRecipeRemove,
  mockAddRecipeIngredients,
} = vi.hoisted(() => ({
  mockRecipeList: vi.fn(),
  mockRecipeFromUrl: vi.fn(),
  mockRecipeUpdate: vi.fn(),
  mockRecipeRemove: vi.fn(),
  mockAddRecipeIngredients: vi.fn(),
}));

vi.mock('../lib/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../lib/api')>();
  return {
    ...actual,
    endpoints: {
      ...actual.endpoints,
      recipes: {
        ...actual.endpoints.recipes,
        list: mockRecipeList,
        fromUrl: mockRecipeFromUrl,
        update: mockRecipeUpdate,
        remove: mockRecipeRemove,
      },
      shoppingList: {
        ...actual.endpoints.shoppingList,
        addRecipeIngredients: mockAddRecipeIngredients,
      },
    },
  };
});

function recipe(over: Partial<RecipeRead> = {}): RecipeRead {
  return {
    id: 'r-1',
    title: 'Weeknight Chili',
    source_url: 'https://example.com/chili',
    directions: 'Simmer everything for an hour.\nServe with cornbread.',
    servings: 4,
    has_image: true,
    ingredients: [
      { id: 'i-1', name: 'Chili beans', quantity: 2, unit: 'can' },
      { id: 'i-2', name: 'Beef', quantity: 500, unit: 'g' },
    ],
    created_at: '2026-12-20T10:00:00Z',
    updated_at: '2026-12-20T10:00:00Z',
    ...over,
  };
}

let recipes: RecipeRead[] = [];

beforeEach(() => {
  mockRecipeList.mockReset();
  mockRecipeFromUrl.mockReset();
  mockRecipeUpdate.mockReset();
  mockRecipeRemove.mockReset();
  mockAddRecipeIngredients.mockReset();
  recipes = [recipe()];
  mockRecipeList.mockImplementation(() => Promise.resolve([...recipes]));
});

describe('RecipesScreen', () => {
  it('lists recipes and shows the detail when one is selected', async () => {
    render(<RecipesScreen />);
    await vi.waitFor(() => {
      expect(screen.getByRole('button', { name: /Weeknight Chili/ })).toBeInTheDocument();
    });
    // The list row carries the title plus servings and created date.
    expect(screen.getByText(/4 servings/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Weeknight Chili/ }));
    // The detail opens as a portal modal, not a stacked panel.
    const dialog = screen.getByRole('dialog', { name: 'Weeknight Chili' });
    expect(within(dialog).getByRole('heading', { name: 'Weeknight Chili' })).toBeInTheDocument();
    expect(within(dialog).getByText(/Simmer everything for an hour/)).toBeInTheDocument();
    expect(within(dialog).getByText('Chili beans')).toBeInTheDocument();
    expect(within(dialog).getByText('2 can')).toBeInTheDocument();
    expect(within(dialog).getByText('Beef')).toBeInTheDocument();
  });

  it('adds a recipe from a link and selects it', async () => {
    const created = recipe({ id: 'r-2', title: 'Banana Bread', source_url: null });
    mockRecipeFromUrl.mockResolvedValue(created);
    render(<RecipesScreen />);
    await vi.waitFor(() => {
      expect(mockRecipeList).toHaveBeenCalledTimes(1);
    });

    fireEvent.change(screen.getByLabelText('Recipe link'), {
      target: { value: 'https://example.com/banana' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Add from link' }));

    await vi.waitFor(() => {
      expect(mockRecipeFromUrl).toHaveBeenCalledWith('https://example.com/banana');
    });
    await vi.waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Banana Bread' })).toBeInTheDocument();
    });
    // The new recipe also lands in the saved list.
    expect(screen.getByRole('button', { name: /Banana Bread/ })).toBeInTheDocument();
  });

  it('shows the 502 upstream-error message and its stage/url details', async () => {
    mockRecipeFromUrl.mockRejectedValue(
      new ApiError(502, {
        code: 'upstream-error',
        message: 'Could not extract that recipe page.',
        details: { stage: 'fetch', url: 'https://example.com/broken' },
      }),
    );
    render(<RecipesScreen />);
    await vi.waitFor(() => {
      expect(mockRecipeList).toHaveBeenCalledTimes(1);
    });

    fireEvent.change(screen.getByLabelText('Recipe link'), {
      target: { value: 'https://example.com/broken' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Add from link' }));

    await vi.waitFor(() => {
      expect(screen.getByText('Could not extract that recipe page.')).toBeInTheDocument();
    });
    expect(screen.getByText('stage: fetch')).toBeInTheDocument();
    expect(screen.getByText('https://example.com/broken')).toBeInTheDocument();
  });

  it('edits the title inline and PATCHes the whole ingredient set', async () => {
    const updated = recipe({ title: 'Slow Cooker Chili' });
    mockRecipeUpdate.mockResolvedValue(updated);
    render(<RecipesScreen />);
    await vi.waitFor(() => {
      expect(screen.getByRole('button', { name: /Weeknight Chili/ })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Weeknight Chili/ }));
    fireEvent.click(screen.getByRole('button', { name: 'Edit' }));
    fireEvent.change(screen.getByLabelText('Title'), {
      target: { value: 'Slow Cooker Chili' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Save changes' }));

    await vi.waitFor(() => {
      expect(mockRecipeUpdate).toHaveBeenCalledWith('r-1', {
        title: 'Slow Cooker Chili',
        servings: 4,
        ingredients: [
          { name: 'Chili beans', quantity: 2, unit: 'can' },
          { name: 'Beef', quantity: 500, unit: 'g' },
        ],
      });
    });
    await vi.waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Slow Cooker Chili' })).toBeInTheDocument();
    });
  });

  it('deletes the selected recipe after confirmation', async () => {
    mockRecipeRemove.mockImplementation((id: string) => {
      recipes = recipes.filter((r) => r.id !== id);
      return Promise.resolve(undefined);
    });
    render(<RecipesScreen />);
    await vi.waitFor(() => {
      expect(screen.getByRole('button', { name: /Weeknight Chili/ })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Weeknight Chili/ }));
    fireEvent.click(screen.getByRole('button', { name: 'Delete' }));
    const dialog = screen.getByRole('alertdialog');
    fireEvent.click(within(dialog).getByRole('button', { name: 'Delete' }));

    await vi.waitFor(() => {
      expect(mockRecipeRemove).toHaveBeenCalledWith('r-1');
    });
    await vi.waitFor(() => {
      expect(screen.queryByRole('button', { name: /Weeknight Chili/ })).not.toBeInTheDocument();
    });
  });

  it('adds the ingredients to the shopping list with the chosen servings', async () => {
    mockAddRecipeIngredients.mockResolvedValue([
      { id: 's-1', name: 'Chili beans', quantity: 1, unit: 'can', done: false, created_at: '' },
      { id: 's-2', name: 'Beef', quantity: 250, unit: 'g', done: false, created_at: '' },
      { id: 's-3', name: 'Cornbread mix', quantity: 1, unit: 'box', done: false, created_at: '' },
    ]);
    render(<RecipesScreen />);
    await vi.waitFor(() => {
      expect(screen.getByRole('button', { name: /Weeknight Chili/ })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Weeknight Chili/ }));
    const servings = screen.getByLabelText('Servings for the list');
    // Defaults to the recipe's own servings.
    expect(servings).toHaveValue(4);
    fireEvent.change(servings, { target: { value: '2' } });
    fireEvent.click(screen.getByRole('button', { name: 'Add to shopping list' }));

    await vi.waitFor(() => {
      expect(mockAddRecipeIngredients).toHaveBeenCalledWith('r-1', 2);
    });
    await vi.waitFor(() => {
      expect(
        screen.getByText(/Added to the shopping list — 3 items on it now\./),
      ).toBeInTheDocument();
    });
  });

  it('quick-adds a card to the shopping list without opening the modal', async () => {
    mockAddRecipeIngredients.mockResolvedValue([]);
    render(<RecipesScreen />);
    await vi.waitFor(() => {
      expect(screen.getByRole('button', { name: /Weeknight Chili/ })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: 'Quick add to shopping list' }));

    await vi.waitFor(() => {
      expect(mockAddRecipeIngredients).toHaveBeenCalledWith('r-1', 1);
    });
    expect(screen.queryByText('Servings for the list')).not.toBeInTheDocument();
  });

  it('renders the stored image as a thumbnail in the list row and the detail panel', async () => {
    const { container } = render(<RecipesScreen />);
    await vi.waitFor(() => {
      expect(screen.getByRole('button', { name: /Weeknight Chili/ })).toBeInTheDocument();
    });

    const rowImg = container.querySelector('.recipe-row img.recipe-thumb');
    expect(rowImg).not.toBeNull();
    expect(rowImg).toHaveAttribute('src', '/api/v1/recipes/r-1/image');

    fireEvent.click(screen.getByRole('button', { name: /Weeknight Chili/ }));
    // The modal is portaled to document.body, so query the document, not container.
    const detailImg = document.querySelector(
      '.recipe-detail-modal .recipe-head img.recipe-thumb-detail',
    );
    expect(detailImg).not.toBeNull();
    expect(detailImg).toHaveAttribute('src', '/api/v1/recipes/r-1/image');
  });

  it('renders a placeholder, never an img, when the recipe has no stored image', async () => {
    recipes = [recipe({ has_image: false })];
    const { container } = render(<RecipesScreen />);
    await vi.waitFor(() => {
      expect(screen.getByRole('button', { name: /Weeknight Chili/ })).toBeInTheDocument();
    });

    const rowPlaceholder = container.querySelector('.recipe-row .recipe-thumb-placeholder');
    expect(rowPlaceholder).toBeInTheDocument();
    expect(rowPlaceholder).toHaveTextContent('W');
    expect(container.querySelector('.recipe-row img')).toBeNull();

    fireEvent.click(screen.getByRole('button', { name: /Weeknight Chili/ }));
    expect(
      document.querySelector('.recipe-detail-modal .recipe-head .recipe-thumb-detail'),
    ).toBeInTheDocument();
    expect(document.querySelector('.recipe-detail-modal img')).toBeNull();
  });

  it('uses the two-column split layout container for the recipes layout', async () => {
    const { container } = render(<RecipesScreen />);
    await vi.waitFor(() => {
      expect(screen.getByRole('button', { name: /Weeknight Chili/ })).toBeInTheDocument();
    });

    const layout = container.querySelector('.section-body .recipe-grid');
    expect(layout).not.toBeNull();
    expect(layout).toHaveClass('recipe-grid', 'stagger');
  });

  it('steps through the directions one at a time in stored order', async () => {
    recipes = [recipe({ directions: 'Step one.\n\nStep two.' })];
    render(<RecipesScreen />);
    await vi.waitFor(() => {
      expect(screen.getByRole('button', { name: /Weeknight Chili/ })).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('button', { name: /Weeknight Chili/ }));

    const dialog = screen.getByRole('dialog', { name: 'Weeknight Chili' });
    const prev = within(dialog).getByRole('button', { name: '← Prev' });
    const next = within(dialog).getByRole('button', { name: 'Next →' });
    // The first stored step shows first; Prev is disabled at the start.
    expect(within(dialog).getByText('1.')).toBeInTheDocument();
    expect(within(dialog).getByText('Step one.')).toBeInTheDocument();
    expect(prev).toBeDisabled();
    expect(within(dialog).getByRole('status')).toHaveTextContent('Step 1 of 2');

    fireEvent.click(next);
    expect(within(dialog).getByText('2.')).toBeInTheDocument();
    expect(within(dialog).getByText('Step two.')).toBeInTheDocument();
    expect(within(dialog).getByRole('status')).toHaveTextContent('Step 2 of 2');
    expect(next).toBeDisabled();
    expect(prev).toBeEnabled();

    fireEvent.click(prev);
    expect(within(dialog).getByText('Step one.')).toBeInTheDocument();
    expect(within(dialog).getByRole('status')).toHaveTextContent('Step 1 of 2');
  });

  it('renders no slideshow when the directions are empty', async () => {
    recipes = [recipe({ directions: '   \n\n  ' })];
    render(<RecipesScreen />);
    await vi.waitFor(() => {
      expect(screen.getByRole('button', { name: /Weeknight Chili/ })).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('button', { name: /Weeknight Chili/ }));

    const dialog = screen.getByRole('dialog', { name: 'Weeknight Chili' });
    expect(within(dialog).queryByText(/Step/)).not.toBeInTheDocument();
    expect(within(dialog).queryByRole('status')).not.toBeInTheDocument();
  });
});