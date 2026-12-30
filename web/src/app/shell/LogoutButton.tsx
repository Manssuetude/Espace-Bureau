import { useNavigate } from "react-router-dom";

import { Icon } from "@/app/shell/Icon";
import { Button } from "@/components/common";
import { useLogout } from "@/modules/socle/hooks";

export function LogoutButton({ className }: { className?: string }) {
  const navigate = useNavigate();
  const logout = useLogout();
  return (
    <Button
      variant="secondary"
      size="sm"
      className={className}
      loading={logout.isPending}
      leftIcon={<Icon name="right-from-bracket" />}
      onClick={() => logout.mutate(undefined, { onSettled: () => navigate("/connexion", { replace: true }) })}
    >
      Se déconnecter
    </Button>
  );
}
