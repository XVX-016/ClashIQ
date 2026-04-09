type SkeletonProps = {
  className?: string;
};

function joinClasses(...values: Array<string | undefined>) {
  return values.filter(Boolean).join(" ");
}

export function SkeletonBlock({ className }: SkeletonProps) {
  return <div className={joinClasses("skeleton rounded-2xl", className)} />;
}

export function PanelSkeleton({ lines = 3, className }: { lines?: number; className?: string }) {
  return (
    <div className={joinClasses("card-panel rounded-[1.75rem] p-5", className)}>
      <SkeletonBlock className="h-4 w-28" />
      <div className="mt-4 space-y-3">
        {Array.from({ length: lines }).map((_, index) => (
          <SkeletonBlock key={index} className={index === lines - 1 ? "h-4 w-2/3" : "h-4 w-full"} />
        ))}
      </div>
    </div>
  );
}
