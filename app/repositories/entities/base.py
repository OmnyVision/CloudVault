from sqlalchemy import Index, MetaData
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.schema import ColumnCollectionConstraint

METADATA = MetaData(
    naming_convention={
        "all_column_names": lambda constraint, _table: "_".join(
            constraint.columns.keys()
            if isinstance(constraint, (ColumnCollectionConstraint, Index))
            else [],
        ),
        # A string mnemonic for primary key.
        "pk": "pk__%(table_name)s",
        # A string mnemonic for index.
        "ix": "ix__%(table_name)s__%(all_column_names)s",
        # A string mnemonic for foreign key.
        "fk": "fk__%(table_name)s__%(all_column_names)s__%(referred_table_name)s",
        # A string mnemonic for unique constraint.
        "uq": "uq__%(table_name)s__%(all_column_names)s",
        # A string mnemonic for check constraint.
        "ck": "ck__%(table_name)s__%(constraint_name)s",
    },
)


class Base(DeclarativeBase):
    metadata = METADATA
