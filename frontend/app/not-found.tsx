import Link from "next/link";
import { Stage } from "@/components/ui/glassy-dashboard";

export default function NotFound() {
  return (
    <Stage>
      <h1 className="text-title font-semibold">This page does not exist</h1>
      <p className="mt-3 text-muted-foreground">
        The address may have a typo.{" "}
        <Link href="/" className="text-foreground underline underline-offset-4">
          Look up a stock
        </Link>
      </p>
    </Stage>
  );
}
