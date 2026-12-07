import type { Metadata } from "next";
import { SearchPage } from "@/components/search/SearchPage";

export const metadata: Metadata = {
  title: "Search",
  description: "Search active doctors and clinics by name, city and specialty.",
};

export default function SearchRoutePage() {
  return <SearchPage />;
}
