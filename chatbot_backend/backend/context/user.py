from dataclasses import dataclass, field
from typing import FrozenSet, Optional, Tuple


@dataclass(frozen=True)
class UserContext:


    user_id: Optional[int] = None
    display_name: Optional[str] = None
    role: Optional[str] = None
    modules: Tuple[str, ...] = ()
    is_admin: bool = False
    
    permissions: FrozenSet[str] = field(default_factory=frozenset)
