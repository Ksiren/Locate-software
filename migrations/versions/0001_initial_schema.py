import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None

_USERS = "users"
_ACCESS_TOKENS = "access_tokens"
_ITEMS = "items"
_CLAIMS = "claims"
_ISSUANCES = "issuances"
_USER_ID = "users.id"
_ITEM_ID = "items.id"
_PYTHON_WHITESPACE = (
    r"\u0009-\u000D\u001C-\u0020\u0085\u00A0\u1680\u2000-\u200A"
    r"\u2028\u2029\u202F\u205F\u3000"
)


def upgrade() -> None:
    op.create_table(
        _USERS,
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("login", sa.Text(), nullable=False, unique=True),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column("role", sa.Text(), nullable=False, server_default="applicant"),
        sa.CheckConstraint(
            "role IN ('applicant', 'registration_staff', 'responsible_staff')",
            name="valid_user_role",
        ),
    )
    op.create_table(
        _ACCESS_TOKENS,
        sa.Column("token_hash", sa.Text(), primary_key=True),
        sa.Column("user_id", sa.BigInteger(), sa.ForeignKey(_USER_ID), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("token_hash ~ '^[0-9a-f]{64}$'", name="valid_token_hash"),
        sa.CheckConstraint(
            "expires_at - issued_at = INTERVAL '48 hours'", name="fixed_token_lifetime"
        ),
    )
    op.create_table(
        _ITEMS,
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("public_description", sa.Text(), nullable=False),
        sa.Column("hidden_features", sa.Text(), nullable=False),
        sa.Column("found_place", sa.Text(), nullable=False),
        sa.Column("found_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.Text(), nullable=False, server_default="on_hold"),
        sa.CheckConstraint("status IN ('on_hold', 'issued')", name="valid_item_status"),
    )
    op.create_table(
        _CLAIMS,
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("item_id", sa.BigInteger(), sa.ForeignKey(_ITEM_ID), nullable=False),
        sa.Column("author_id", sa.BigInteger(), sa.ForeignKey(_USER_ID), nullable=False),
        sa.Column("applicant_details", sa.Text(), nullable=False),
        sa.Column("ownership_evidence", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False, server_default="pending"),
        sa.Column("rejection_reason", sa.Text()),
        sa.CheckConstraint(
            "status IN ('pending', 'approved', 'rejected')", name="valid_claim_status"
        ),
        sa.CheckConstraint(
            "(status = 'rejected' AND rejection_reason IS NOT NULL "
            f"""AND rejection_reason COLLATE "C" ~ '[^{_PYTHON_WHITESPACE}]') OR """
            "(status <> 'rejected' AND rejection_reason IS NULL)",
            name="valid_rejection_reason",
        ),
    )
    op.create_index("ix_claims_author_id", _CLAIMS, ["author_id"])
    op.create_index("ix_claims_item_id", _CLAIMS, ["item_id"])
    op.create_table(
        _ISSUANCES,
        sa.Column("id", sa.BigInteger(), sa.Identity(), primary_key=True),
        sa.Column("item_id", sa.BigInteger(), sa.ForeignKey(_ITEM_ID), nullable=False, unique=True),
        sa.Column("claim_id", sa.BigInteger(), sa.ForeignKey("claims.id"), nullable=False),
        sa.Column("recipient_id", sa.BigInteger(), sa.ForeignKey(_USER_ID), nullable=False),
        sa.Column("issued_by_id", sa.BigInteger(), sa.ForeignKey(_USER_ID), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table(_ISSUANCES)
    op.drop_table(_CLAIMS)
    op.drop_table(_ACCESS_TOKENS)
    op.drop_table(_ITEMS)
    op.drop_table(_USERS)
