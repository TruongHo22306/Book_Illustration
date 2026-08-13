import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";

import App from "./App";

test("renders the application title", () => {
  render(<App />);

  expect(screen.getByText("Book Illustration Studio")).toBeVisible();
});
