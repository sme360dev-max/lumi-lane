/** The weekly opening hours, as Django sends them: days that share the same hours, "07:00" to "16:00". */
export interface Hours {
  days: string[];
  opens: string;
  closes: string;
}

/** Sunday first, like Date.getDay(). */
const SUNDAY_FIRST = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
const WEEK = [...SUNDAY_FIRST.slice(1), 'Sunday'];
const CLOCK = /^([01]\d|2[0-3]):[0-5]\d$/;

export function isHours(value: unknown): value is Hours[] {
  return (
    Array.isArray(value) &&
    value.length > 0 &&
    value.every(
      (row) =>
        Array.isArray(row?.days) &&
        row.days.length > 0 &&
        row.days.every((day: unknown) => WEEK.includes(day as string)) &&
        CLOCK.test(row.opens) &&
        CLOCK.test(row.closes) &&
        row.opens < row.closes,
    )
  );
}

const minutes = (clock: string) => Number(clock.slice(0, 2)) * 60 + Number(clock.slice(3));

/** "16:00" → "4:00pm" */
function spoken(clock: string) {
  const hour = Number(clock.slice(0, 2));
  return `${((hour + 11) % 12) + 1}${clock.slice(2)}${hour < 12 ? 'am' : 'pm'}`;
}

/** The week to read: days in a row with the same hours share a line, closed days included. */
export function hoursLines(hours: Hours[]): { label: string; time: string }[] {
  const runs: { first: string; last: string; time: string }[] = [];
  for (const day of WEEK) {
    const row = hours.find((h) => h.days.includes(day));
    const time = row ? `${spoken(row.opens)} to ${spoken(row.closes)}` : 'Closed';
    const run = runs[runs.length - 1];
    if (run?.time === time) run.last = day;
    else runs.push({ first: day, last: day, time });
  }
  return runs.map(({ first, last, time }) => ({
    label: runs.length === 1 ? 'Every day' : first === last ? first : `${first} to ${last}`,
    time,
  }));
}

/** Opening and closing time in minutes after midnight, or null when closed. `weekday` is Date.getDay(). */
export function openOn(hours: Hours[], weekday: number): { opens: number; closes: number } | null {
  const row = hours.find((h) => h.days.includes(SUNDAY_FIRST[weekday] ?? ''));
  return row ? { opens: minutes(row.opens), closes: minutes(row.closes) } : null;
}
