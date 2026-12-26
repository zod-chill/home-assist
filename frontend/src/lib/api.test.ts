import { describe, expect, it } from 'vitest';
import { ApiError } from './api';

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
