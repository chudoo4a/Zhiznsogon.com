import { Button, type ButtonProps } from "@mui/material";
import type { ElementType } from "react";

export type AppButtonProps = ButtonProps & {
  to?: string;
  href?: string;
  target?: string;
  rel?: string;
  component?: ElementType;
};

export function AppButton(props: AppButtonProps) {
  return <Button disableElevation {...props} />;
}
