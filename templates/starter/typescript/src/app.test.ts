import { expect, test } from 'vitest';
import { greeting } from './app';

test('greets by name', () => {
  expect(greeting('world')).toBe('Hello, world!');
});
