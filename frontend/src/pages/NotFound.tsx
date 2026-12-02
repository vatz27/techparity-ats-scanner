import { Compass } from "lucide-react";
import { Link } from "react-router-dom";

import { EmptyState } from "@/components/Layout";
import { buttonVariants } from "@/components/ui/button";

export default function NotFound() {
  return (
    <EmptyState
      heading="h1"
      icon={<Compass />}
      title="Page not found"
      body="The page you're looking for doesn't exist or has moved."
      action={
        <Link to="/" className={buttonVariants()}>
          Go home
        </Link>
      }
    />
  );
}
