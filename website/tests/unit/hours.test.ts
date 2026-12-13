// The weekly hours from Django admin: how they read on the website, and the pickup times they allow.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { hoursLines, isHours, openOn } from '../../src/lib/hours.ts';

const weekdays = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday'];
const hours = [
  { days: [...weekdays, 'Saturday'], opens: '07:00', closes: '16:00' },
  { days: ['Sunday'], opens: '08:00', closes: '16:00' },
];

test('the hours read as the website writes them', () => {
  assert.deepEqual(hoursLines(hours), [
    { label: 'Monday to Saturday', time: '7:00am to 4:00pm' },
    { label: 'Sunday', time: '8:00am to 4:00pm' },
  ]);
  assert.deepEqual(hoursLines([{ days: [...weekdays, 'Saturday', 'Sunday'], opens: '07:30', closes: '12:00' }]), [
    { label: 'Every day', time: '7:30am to 12:00pm' },
  ]);
});

test('closed days say so', () => {
  assert.deepEqual(hoursLines([{ days: ['Tuesday', 'Wednesday'], opens: '07:00', closes: '16:00' }]), [
    { label: 'Monday', time: 'Closed' },
    { label: 'Tuesday to Wednesday', time: '7:00am to 4:00pm' },
    { label: 'Thursday to Sunday', time: 'Closed' },
  ]);
  assert.equal(openOn([{ days: weekdays, opens: '07:00', closes: '16:00' }], 0), null);
  assert.deepEqual(openOn(hours, 0), { opens: 480, closes: 960 });
});

test('hours that make no sense are ignored', () => {
  assert.equal(isHours(hours), true);
  const wrong = [
    undefined,
    [],
    [{ days: [], opens: '07:00', closes: '16:00' }],
    [{ days: ['Mon'], opens: '07:00', closes: '16:00' }],
    [{ days: ['Monday'], opens: '16:00', closes: '07:00' }],
  ];
  for (const value of wrong) assert.equal(isHours(value), false);
});
