import Link from "next/link";

export default function NotFound() {
  return (
    <div className="flex flex-col items-center justify-center min-h-screen bg-[#FAF6EE] text-[#111111] p-6 text-center font-mono">
      <h2 className="text-2xl font-bold mb-2">404 - Page Not Found</h2>
      <p className="text-sm text-[#6B665F] mb-6">The requested resource could not be found.</p>
      <Link
        href="/"
        className="px-4 py-2 bg-[#111111] text-white rounded-lg text-xs font-semibold hover:bg-black transition-colors"
      >
        Return to Dashboard
      </Link>
    </div>
  );
}
