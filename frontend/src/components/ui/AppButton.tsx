import { Button, type ButtonProps } from "@mui/material";
import type React from "react";

export type AppButtonProps = ButtonProps & {
  to?: string;
  href?: string;
  target?: string;
  rel?: string;
  state?: unknown;
  component?: React.ElementType;
};

export function AppButton(props: AppButtonProps) {
  return <Button disableElevation {...props} />;
}
