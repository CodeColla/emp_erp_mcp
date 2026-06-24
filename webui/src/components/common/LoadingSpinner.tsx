export default function LoadingSpinner({ size = 8 }: { size?: number }) {
  return (
    <div className="flex items-center justify-center py-12">
      <div
        className={`w-${size} h-${size} border-4 border-blue-200 border-t-blue-600 rounded-full animate-spin`}
      />
    </div>
  );
}
