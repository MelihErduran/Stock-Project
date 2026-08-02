/** Tiny classname joiner — keeps the UI kit dependency-free. */
export function cn(
  ...parts: Array<string | number | bigint | boolean | null | undefined>
): string {
  return parts.filter((part) => typeof part === "string" && part).join(" ");
}
