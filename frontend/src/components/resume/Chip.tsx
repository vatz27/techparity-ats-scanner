export { Chip } from "./ui";

/** Small count inside a chip (`.chip .n`). */
export const ChipCount = ({ n }: { n: number }) => <span className="n">{n}</span>;
