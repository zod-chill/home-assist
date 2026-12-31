/**
 * Component tests for the topics view: the list rendering (badges, interval,
 * next-run, loading and empty states), the create form with its validation,
 * run-now outcome feedback, delete with confirm bar, the enabled toggle, and
 * the per-topic summaries panel including selection toggling.
 *
 * The API layer is mocked at the module boundary (`../lib/api`) and the toast
 * store at `../components/toastStore` so toast assertions stay deterministic.
 */
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, within } from '@testing-library/react';
import { TopicsScreen } from './TopicsScreen';
import type { TopicRead, TopicSummaryRead } from '../lib/types';

const {
  mockList,
  mockCreate,
  mockUpdate,
  mockRemove,
  mockRun,
  mockSummaries,
  mockPushToast,
} = vi.hoisted(() => ({
  mockList: vi.fn(),
  mockCreate: vi.fn(),
  mockUpdate: vi.fn(),
  mockRemove: vi.fn(),
  mockRun: vi.fn(),
  mockSummaries: vi.fn(),
  mockPushToast: vi.fn(),
}));

vi.mock('../lib/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../lib/api')>();
  return {
    ...actual,
    endpoints: {
      ...actual.endpoints,
      topics: {
        ...actual.endpoints.topics,
        list: mockList,
        create: mockCreate,
        update: mockUpdate,
        remove: mockRemove,
        run: mockRun,
        summaries: mockSummaries,
      },
    },
  };
});

vi.mock('../components/toastStore', () => ({
  pushToast: mockPushToast,
}));

function topic(over: Partial<TopicRead> = {}): TopicRead {
  return {
    id: 't-1',
    name: 'Vaporwave releases',
    query: 'vaporwave album release',
    tolerance: 'moderate',
    interval_hours: 3,
    enabled: true,
    next_run_at: null,
    last_run_at: null,
    created_at: '2026-12-20T09:00:00Z',
    updated_at: '2026-12-20T09:00:00Z',
    ...over,
  };
}

function summary(over: Partial<TopicSummaryRead> = {}): TopicSummaryRead {
  return {
    id: 's-1',
    topic_id: 't-1',
    title: 'New vaporwave LP announced',
    summary: 'The label confirmed a spring release.',
    source: 'bandcamp.com',
    link: 'https://bandcamp.com/example',
    relevance: 0.92,
    created_at: '2026-12-30T08:00:00Z',
    ...over,
  };
}

let topics: TopicRead[] = [];

beforeEach(() => {
  mockList.mockReset();
  mockCreate.mockReset();
  mockUpdate.mockReset();
  mockRemove.mockReset();
  mockRun.mockReset();
  mockSummaries.mockReset();
  mockPushToast.mockReset();
  topics = [
    topic(),
    topic({
      id: 't-2',
      name: 'City pop imports',
      query: 'city pop 12inch',
      tolerance: 'high',
      interval_hours: 12,
      enabled: false,
      next_run_at: '2027-01-02T00:00:00Z',
    }),
  ];
  mockList.mockResolvedValue(topics);
  mockSummaries.mockResolvedValue([]);
});

describe('TopicsScreen', () => {
  it('shows a skeleton while loading, then the topics in API order', async () => {
    let resolveList: (value: TopicRead[]) => void = () => {};
    mockList.mockReturnValueOnce(new Promise<TopicRead[]>((resolve) => (resolveList = resolve)));

    const { container } = render(<TopicsScreen />);

    // loading state: skeleton bars, no rows yet
    expect(container.querySelector('.skeleton-stack')).not.toBeNull();
    expect(screen.queryByText('Vaporwave releases')).not.toBeInTheDocument();

    resolveList(topics);
    await vi.waitFor(() => {
      expect(screen.getByText('Vaporwave releases')).toBeInTheDocument();
    });

    const rows = screen.getAllByText(/Vaporwave releases|City pop imports/);
    expect(rows).toHaveLength(2);
    // API order preserved
    expect(rows[0].textContent).toBe('Vaporwave releases');
    expect(rows[1].textContent).toBe('City pop imports');

    // query, tolerance badge, interval, and next-run state per row (scoped:
    // the create form's <option> elements carry the same tolerance words)
    expect(screen.getByText('vaporwave album release')).toBeInTheDocument();
    expect(screen.getByText('city pop 12inch')).toBeInTheDocument();
    const rowOne = rows[0].closest<HTMLElement>('.topic-row-wrap')!;
    const rowTwo = rows[1].closest<HTMLElement>('.topic-row-wrap')!;
    expect(within(rowOne).getByText('moderate')).toBeInTheDocument();
    expect(within(rowTwo).getByText('high')).toBeInTheDocument();
    expect(within(rowOne).getByText('every 3 h')).toBeInTheDocument();
    expect(within(rowTwo).getByText('every 12 h')).toBeInTheDocument();
    expect(within(rowOne).getByText('not scheduled')).toBeInTheDocument();
  });

  it('shows the empty note when there are no topics', async () => {
    mockList.mockResolvedValue([]);
    render(<TopicsScreen />);
    await vi.waitFor(() => {
      expect(screen.getByText('No topics yet — create one on the right.')).toBeInTheDocument();
    });
    expect(screen.getByText('Pick a topic on the left to see its summaries.')).toBeInTheDocument();
  });

  it('surfaces a list error and toasts it', async () => {
    // a non-ApiError flattens to the generic message
    mockList.mockRejectedValue(new Error('Backend exploded'));
    render(<TopicsScreen />);
    await vi.waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('Could not load topics.');
    });
    expect(mockPushToast).toHaveBeenCalledWith('Could not load topics.', 'error');
  });

  it('creates a topic after client-side validation passes', async () => {
    const created = topic({ id: 't-3', name: 'Synthwave drops', query: 'synthwave new' });
    mockCreate.mockResolvedValue(created);
    render(<TopicsScreen />);
    await vi.waitFor(() => {
      expect(screen.getByText('Vaporwave releases')).toBeInTheDocument();
    });

    // empty submit is blocked client-side
    fireEvent.click(screen.getByRole('button', { name: 'Add topic' }));
    expect(screen.getByText('Give the topic a name.')).toBeInTheDocument();
    expect(screen.getByText('Give the topic a search query.')).toBeInTheDocument();
    expect(mockCreate).not.toHaveBeenCalled();

    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'Synthwave drops' } });
    fireEvent.change(screen.getByLabelText('Query'), { target: { value: 'synthwave new' } });
    fireEvent.change(screen.getByLabelText('Tolerance'), { target: { value: 'high' } });
    fireEvent.change(screen.getByLabelText('Interval (hours)'), {
      target: { value: '12' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Add topic' }));

    await vi.waitFor(() => {
      expect(screen.getByText('Synthwave drops')).toBeInTheDocument();
    });
    expect(mockCreate).toHaveBeenCalledWith({
      name: 'Synthwave drops',
      query: 'synthwave new',
      tolerance: 'high',
      interval_hours: 12,
      enabled: true,
    });
    expect(mockPushToast).toHaveBeenCalledWith('Added topic “Synthwave drops”.');
    // form resets after success
    expect((screen.getByLabelText('Name') as HTMLInputElement).value).toBe('');
    expect((screen.getByLabelText('Interval (hours)') as HTMLInputElement).value).toBe('3');
  });

  it('rejects an out-of-range interval on create', async () => {
    render(<TopicsScreen />);
    await vi.waitFor(() => {
      expect(screen.getByText('Vaporwave releases')).toBeInTheDocument();
    });
    fireEvent.change(screen.getByLabelText('Name'), { target: { value: 'x' } });
    fireEvent.change(screen.getByLabelText('Query'), { target: { value: 'y' } });
    fireEvent.change(screen.getByLabelText('Interval (hours)'), { target: { value: '0' } });
    fireEvent.click(screen.getByRole('button', { name: 'Add topic' }));
    expect(
      screen.getByText('Interval must be a whole number of hours, 1–720.'),
    ).toBeInTheDocument();
    expect(mockCreate).not.toHaveBeenCalled();
  });

  it('runs a topic now and reports the outcome inline and as a toast', async () => {
    mockRun.mockResolvedValue({
      topic_id: 't-1',
      searched: 6,
      stored: 2,
      duplicates: 1,
      filtered: 3,
    });
    // the post-run reload returns the topic with a fresh next_run_at
    const rerun = topic({ next_run_at: '2026-12-31T15:00:00Z' });
    mockList.mockResolvedValueOnce(topics).mockResolvedValue([rerun, topics[1]]);

    render(<TopicsScreen />);
    await vi.waitFor(() => {
      expect(screen.getByText('Vaporwave releases')).toBeInTheDocument();
    });

    const row = screen.getByText('Vaporwave releases').closest<HTMLElement>('.topic-row-wrap')!;
    const runButton = within(row).getByRole('button', { name: 'Run now' });
    fireEvent.click(runButton);

    await vi.waitFor(() => {
      expect(screen.getByRole('status')).toHaveTextContent(
        'Searched 6 · stored 2 · 1 duplicates · 3 filtered',
      );
    });
    expect(mockRun).toHaveBeenCalledWith('t-1');
    expect(mockPushToast).toHaveBeenCalledWith(
      'Ran “Vaporwave releases”: 2 new, 1 duplicate, 3 filtered.',
    );
    // the list reloaded so the row reflects the new next run; the run note
    // survives the reload (keyed by topic id). Re-query inside the poll:
    // the reload briefly unmounts the list into a Skeleton, so anything
    // captured before it goes stale.
    expect(mockList).toHaveBeenCalledTimes(2);
    await vi.waitFor(() => {
      const liveRow = screen.getByText('Vaporwave releases').closest<HTMLElement>('.topic-row-wrap')!;
      expect(within(liveRow).getByRole('button', { name: 'Run now' })).not.toBeDisabled();
      expect(within(liveRow).getByRole('status')).toHaveTextContent(
        'Searched 6 · stored 2 · 1 duplicates · 3 filtered',
      );
    });
  });

  it('deletes a topic through the confirm bar', async () => {
    mockRemove.mockResolvedValue(undefined);
    render(<TopicsScreen />);
    await vi.waitFor(() => {
      expect(screen.getByText('Vaporwave releases')).toBeInTheDocument();
    });

    const row = screen.getByText('Vaporwave releases').closest<HTMLElement>('.topic-row-wrap')!;
    fireEvent.click(within(row).getByRole('button', { name: 'Delete' }));

    const confirm = screen.getByRole('alertdialog', { name: 'Delete Vaporwave releases?' });
    expect(confirm).toHaveTextContent('Delete “Vaporwave releases”?');

    // cancel closes the bar without calling the API
    fireEvent.click(within(confirm).getByRole('button', { name: 'Cancel' }));
    expect(screen.queryByRole('alertdialog')).not.toBeInTheDocument();
    expect(mockRemove).not.toHaveBeenCalled();

    // reopen and confirm
    fireEvent.click(within(row).getByRole('button', { name: 'Delete' }));
    fireEvent.click(within(screen.getByRole('alertdialog')).getByRole('button', { name: 'Delete' }));

    await vi.waitFor(() => {
      expect(screen.queryByText('Vaporwave releases')).not.toBeInTheDocument();
    });
    expect(mockRemove).toHaveBeenCalledWith('t-1');
    expect(mockPushToast).toHaveBeenCalledWith('Deleted “Vaporwave releases”.');
    // the other topic survives
    expect(screen.getByText('City pop imports')).toBeInTheDocument();
  });

  it('toggles enabled with a PATCH and the due-now / paused toasts', async () => {
    const paused = topic({ enabled: false, next_run_at: null });
    const resumed = topic({ enabled: true, next_run_at: '2026-12-31T12:00:00Z' });
    mockUpdate.mockResolvedValueOnce(paused).mockResolvedValueOnce(resumed);

    render(<TopicsScreen />);
    await vi.waitFor(() => {
      expect(screen.getByText('Vaporwave releases')).toBeInTheDocument();
    });

    const row = screen.getByText('Vaporwave releases').closest<HTMLElement>('.topic-row-wrap')!;
    const toggle = within(row).getByRole('checkbox', { name: 'Disable Vaporwave releases' });
    expect(toggle).toBeChecked();
    fireEvent.click(toggle);

    await vi.waitFor(() => {
      expect(mockUpdate).toHaveBeenCalledWith('t-1', { enabled: false });
    });
    expect(mockPushToast).toHaveBeenCalledWith('“Vaporwave releases” paused.');
    await vi.waitFor(() => {
      expect(within(row).getByRole('checkbox', { name: 'Enable Vaporwave releases' })).not.toBeChecked();
    });

    // re-enabling makes it due immediately
    fireEvent.click(within(row).getByRole('checkbox', { name: 'Enable Vaporwave releases' }));
    await vi.waitFor(() => {
      expect(mockUpdate).toHaveBeenCalledWith('t-1', { enabled: true });
    });
    expect(mockPushToast).toHaveBeenCalledWith('“Vaporwave releases” enabled — due now.');
  });

  it('loads and renders summaries for the picked topic, and toggles off', async () => {
    mockSummaries.mockResolvedValue([
      summary(),
      summary({
        id: 's-2',
        title: 'Mixtape compilation',
        source: 'youtube.com',
        link: 'https://youtube.com/watch?v=x',
        relevance: 0.55,
      }),
    ]);

    render(<TopicsScreen />);
    await vi.waitFor(() => {
      expect(screen.getByText('Vaporwave releases')).toBeInTheDocument();
    });

    const pick = screen.getByRole('button', { name: /Vaporwave releases/ });
    expect(pick).toHaveAttribute('aria-pressed', 'false');
    fireEvent.click(pick);

    await vi.waitFor(() => {
      expect(screen.getByRole('link', { name: 'New vaporwave LP announced' })).toBeInTheDocument();
    });
    expect(mockSummaries).toHaveBeenCalledWith('t-1');
    expect(pick).toHaveAttribute('aria-pressed', 'true');

    const link = screen.getByRole('link', { name: 'New vaporwave LP announced' });
    expect(link).toHaveAttribute('href', 'https://bandcamp.com/example');
    expect(link).toHaveAttribute('target', '_blank');
    expect(screen.getByText('bandcamp.com')).toBeInTheDocument();
    expect(screen.getByText('92%')).toHaveClass('is-hot');
    expect(screen.getByText('55%')).not.toHaveClass('is-hot');
    expect(screen.getByText('youtube.com')).toBeInTheDocument();

    // clicking the same pick again clears the panel
    fireEvent.click(pick);
    expect(screen.getByText('Pick a topic on the left to see its summaries.')).toBeInTheDocument();
    expect(mockSummaries).toHaveBeenCalledTimes(1);
  });

  it('shows the empty-summaries note for a topic with no stored summaries', async () => {
    mockSummaries.mockResolvedValue([]);
    render(<TopicsScreen />);
    await vi.waitFor(() => {
      expect(screen.getByText('Vaporwave releases')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('button', { name: /Vaporwave releases/ }));
    await vi.waitFor(() => {
      expect(
        screen.getByText('No summaries yet for “Vaporwave releases” — run the topic to fetch some.'),
      ).toBeInTheDocument();
    });
  });

  it('edits tolerance, interval, and enabled inline and saves', async () => {
    const saved = topic({ tolerance: 'low', interval_hours: 24, enabled: false });
    mockUpdate.mockResolvedValue(saved);

    render(<TopicsScreen />);
    await vi.waitFor(() => {
      expect(screen.getByText('Vaporwave releases')).toBeInTheDocument();
    });

    const row = screen.getByText('Vaporwave releases').closest<HTMLElement>('.topic-row-wrap')!;
    fireEvent.click(within(row).getByRole('button', { name: 'Edit' }));

    const editForm = row.querySelector<HTMLElement>('form.topic-edit')!;
    fireEvent.change(within(editForm).getByLabelText('Tolerance'), {
      target: { value: 'low' },
    });
    fireEvent.change(within(editForm).getByLabelText('Interval (hours)'), {
      target: { value: '24' },
    });
    fireEvent.click(within(editForm).getByLabelText('Enabled'));
    fireEvent.click(within(editForm).getByRole('button', { name: 'Save' }));

    await vi.waitFor(() => {
      expect(mockUpdate).toHaveBeenCalledWith('t-1', {
        tolerance: 'low',
        interval_hours: 24,
        enabled: false,
      });
    });
    expect(mockPushToast).toHaveBeenCalledWith('Saved “Vaporwave releases”.');
    await vi.waitFor(() => {
      expect(row.querySelector('form.topic-edit')).toBeNull();
    });
    expect(within(row).getByText('low')).toBeInTheDocument();
    expect(within(row).getByText('every 24 h')).toBeInTheDocument();
  });
});
