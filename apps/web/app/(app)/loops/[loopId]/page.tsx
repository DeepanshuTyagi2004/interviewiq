import { LoopDetail } from "../_components/LoopDetail";

type Search = Promise<{ [key: string]: string | string[] | undefined }>;

/** `?book=<nodeId>` (the report's retake and next-round links) opens that round's booking dialog. */
export default async function LoopDetailPage({ params, searchParams }: { params: Promise<{ loopId: string }>; searchParams: Search }) {
  const { loopId } = await params;
  const { book } = await searchParams;
  return <LoopDetail loopId={loopId} bookNodeId={typeof book === "string" && book ? book : undefined} />;
}
