import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiError, endpoints } from './api';

describe('ApiError', () => {
  it('carries the standard {code, message, details} error body', () => {
    const err = new ApiError(404, {
      code: 'not-found',
      message: 'No such notification.',
      details: { id: '00000000-0000-0000-0000-000000000000' },
    });

    expect(err).toBeInstanceOf(Error);
    expect(err.status).toBe(404);
    expect(err.code).toBe('not-found');
    expect(err.message).toBe('No such notification.');
    expect(err.details).toEqual({ id: '00000000-0000-0000-0000-000000000000' });
  });

  it('normalizes a missing details field to null', () => {
    const err = new ApiError(0, {
      code: 'network-error',
      message: 'Could not reach the home-assist server.',
      details: null,
    });

    expect(err.details).toBeNull();
  });
});

/** Stub global fetch with a resolved Response-like object and return the mock. */
function mockFetch(payload: unknown, status = 200) {
  const fn = vi.fn().mockResolvedValue({
    ok: status >= 200 && status < 300,
    status,
    json: async () => payload,
  });
  vi.stubGlobal('fetch', fn);
  return fn;
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe('recipes endpoints', () => {
  it('lists recipes from GET /recipes and parses the array', async () => {
    const fetchMock = mockFetch([{ id: 'r-1', title: 'Chili' }]);
    expect(await endpoints.recipes.list()).toEqual([{ id: 'r-1', title: 'Chili' }]);
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/recipes',
      expect.objectContaining({ method: 'GET' }),
    );
  });

  it('posts the url to /recipes/from-url', async () => {
    const fetchMock = mockFetch({ id: 'r-2' });
    expect(await endpoints.recipes.fromUrl('https://example.com/r')).toEqual({ id: 'r-2' });
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/recipes/from-url',
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({ url: 'https://example.com/r' }),
      }),
    );
  });

  it('gets one recipe from /recipes/{id}', async () => {
    const fetchMock = mockFetch({ id: 'r-1' });
    expect(await endpoints.recipes.get('r-1')).toEqual({ id: 'r-1' });
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/recipes/r-1',
      expect.objectContaining({ method: 'GET' }),
    );
  });

  it('patches a recipe at /recipes/{id}', async () => {
    const fetchMock = mockFetch({ id: 'r-1', title: 'New' });
    expect(await endpoints.recipes.update('r-1', { title: 'New' })).toEqual({
      id: 'r-1',
      title: 'New',
    });
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/recipes/r-1',
      expect.objectContaining({ method: 'PATCH', body: JSON.stringify({ title: 'New' }) }),
    );
  });

  it('deletes a recipe at /recipes/{id} and resolves undefined on 204', async () => {
    const fetchMock = mockFetch(null, 204);
    expect(await endpoints.recipes.remove('r-1')).toBeUndefined();
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/recipes/r-1',
      expect.objectContaining({ method: 'DELETE' }),
    );
  });

  it('surfaces the standard error body as an ApiError', async () => {
    mockFetch({ code: 'not-found', message: 'No such recipe.', details: null }, 404);
    const err = await endpoints.recipes.get('missing').catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect((err as ApiError).status).toBe(404);
    expect((err as ApiError).code).toBe('not-found');
  });
});

describe('shopping-list endpoints', () => {
  it('lists items from GET /shopping-list', async () => {
    const fetchMock = mockFetch([{ id: 's-1', name: 'Eggs' }]);
    expect(await endpoints.shoppingList.list()).toEqual([{ id: 's-1', name: 'Eggs' }]);
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/shopping-list',
      expect.objectContaining({ method: 'GET' }),
    );
  });

  it('posts a new item to /shopping-list/items', async () => {
    const fetchMock = mockFetch({ id: 's-2', name: 'Milk' });
    expect(
      await endpoints.shoppingList.addItem({ name: 'Milk', quantity: 2, unit: 'carton' }),
    ).toEqual({ id: 's-2', name: 'Milk' });
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/shopping-list/items',
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({ name: 'Milk', quantity: 2, unit: 'carton' }),
      }),
    );
  });

  it('patches an item at /shopping-list/items/{id}', async () => {
    const fetchMock = mockFetch({ id: 's-1', name: 'Oat milk' });
    expect(await endpoints.shoppingList.updateItem('s-1', { name: 'Oat milk' })).toEqual({
      id: 's-1',
      name: 'Oat milk',
    });
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/shopping-list/items/s-1',
      expect.objectContaining({ method: 'PATCH' }),
    );
  });

  it('deletes an item at /shopping-list/items/{id}', async () => {
    const fetchMock = mockFetch(null, 204);
    expect(await endpoints.shoppingList.removeItem('s-1')).toBeUndefined();
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/shopping-list/items/s-1',
      expect.objectContaining({ method: 'DELETE' }),
    );
  });

  it('deletes several items with DELETE /shopping-list/items and an ids body', async () => {
    const fetchMock = mockFetch(null, 204);
    expect(await endpoints.shoppingList.removeItems(['s-1', 's-2'])).toBeUndefined();
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/shopping-list/items',
      expect.objectContaining({
        method: 'DELETE',
        body: JSON.stringify({ ids: ['s-1', 's-2'] }),
      }),
    );
  });

  it('toggles done with a bodyless POST to /shopping-list/items/{id}/done', async () => {
    const fetchMock = mockFetch({ id: 's-1', done: true });
    expect(await endpoints.shoppingList.toggleDone('s-1')).toEqual({ id: 's-1', done: true });
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/shopping-list/items/s-1/done',
      expect.objectContaining({ method: 'POST', body: undefined }),
    );
  });

  it('posts recipe ingredients to /shopping-list/add-recipe-ingredients', async () => {
    const fetchMock = mockFetch([{ id: 's-3' }]);
    expect(await endpoints.shoppingList.addRecipeIngredients('r-1', 2)).toEqual([{ id: 's-3' }]);
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/shopping-list/add-recipe-ingredients',
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({ recipe_id: 'r-1', servings: 2 }),
      }),
    );
  });

  it('posts the phone to /shopping-list/sms and parses the result', async () => {
    const fetchMock = mockFetch({
      sent: true,
      recipient: '+12015550123',
      body: 'Milk ×2, eggs ×12',
      error: null,
    });
    expect(await endpoints.shoppingList.sendSms('+12015550123')).toEqual({
      sent: true,
      recipient: '+12015550123',
      body: 'Milk ×2, eggs ×12',
      error: null,
    });
    expect(fetchMock).toHaveBeenCalledWith(
      '/api/v1/shopping-list/sms',
      expect.objectContaining({ method: 'POST', body: JSON.stringify({ phone: '+12015550123' }) }),
    );
  });
});
