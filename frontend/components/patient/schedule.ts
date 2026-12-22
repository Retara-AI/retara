// Match the directory's browser-local dates, including the end date for overnight windows.
export function formatWindow(start: string, end: string): string {
  const from = new Date(start);
  const to = new Date(end);
  if (!(from < to)) return "Time unavailable";
  const options: Intl.DateTimeFormatOptions = {
    month: "short", day: "numeric", year: "numeric",
    hour: "numeric", minute: "2-digit", timeZoneName: "short",
  };
  if (from.getSeconds() || to.getSeconds()) options.second = "2-digit";
  return new Intl.DateTimeFormat("en-US", options).formatRange(from, to);
}
