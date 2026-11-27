/** A timestamp from the API as a short local date; a dash when there is none. */
export const formatDate = (value: string | null) =>
  value ? new Date(value).toLocaleDateString(undefined, { dateStyle: 'medium' }) : '—';
