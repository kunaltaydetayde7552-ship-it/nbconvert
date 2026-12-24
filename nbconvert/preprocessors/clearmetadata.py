"""Module containing a preprocessor that removes metadata from code cells"""

# Copyright (c) IPython Development Team.
# Distributed under the terms of the Modified BSD License.

from traitlets import Bool, Set

from .base import Preprocessor


class ClearMetadataPreprocessor(Preprocessor):
    """
    Removes all the metadata from all code cells in a notebook.
    """

    clear_cell_metadata = Bool(
        True,
        help=("Flag to choose if cell metadata is to be cleared in addition to notebook metadata."),
    ).tag(config=True)
    clear_notebook_metadata = Bool(
        True,
        help=("Flag to choose if notebook metadata is to be cleared in addition to cell metadata."),
    ).tag(config=True)
    preserve_nb_metadata_mask = Set(
        [("language_info", "name")],
        help=(
            "Indicates the key paths to preserve when deleting metadata "
            "across both cells and notebook metadata fields. Tuples of "
            "keys can be passed to preserved specific nested values"
        ),
    ).tag(config=True)
    preserve_cell_metadata_mask = Set(
        help=(
            "Indicates the key paths to preserve when deleting metadata "
            "across both cells and notebook metadata fields. Tuples of "
            "keys can be passed to preserved specific nested values"
        )
    ).tag(config=True)

    def current_key(self, mask_key):
        """Get the current key for a mask key."""
        if isinstance(mask_key, str):
            return mask_key
        if len(mask_key) == 0:
            # Safeguard
            return None
        return mask_key[0]

    def current_mask(self, mask):
        """Get the current mask for a mask."""
        return {self.current_key(k) for k in mask if self.current_key(k) is not None}

    def nested_masks(self, mask):
        """Get the nested masks for a mask."""
        nested = {}
        for key_path in mask:
            if isinstance(key_path, str) or not key_path:
                continue
            key = self.current_key(key_path)
            remainder = key_path[1:]
            if len(remainder) == 1 and isinstance(remainder[0], tuple):
                remainder = remainder[0]
            nested.setdefault(key, set()).add(tuple(remainder))
        return nested

    def _mask_tree(self, mask):
        """Build a tree containing every key path in a metadata mask."""
        tree = {}
        for key_path in mask:
            path = (key_path,) if isinstance(key_path, str) else self._flatten_path(key_path)
            if not path:
                continue
            node = tree
            for key in path[:-1]:
                node = node.setdefault(key, {})
            node[path[-1]] = None
        return tree

    def _flatten_path(self, path):
        """Flatten tuple-wrapped key paths into a sequence of keys."""
        flattened = []
        for key in path:
            if isinstance(key, tuple):
                flattened.extend(self._flatten_path(key))
            else:
                flattened.append(key)
        return tuple(flattened)

    def nested_filter(self, items, mask):
        """Get the nested filter for items given a mask."""
        mask = list(mask)
        if all(
            isinstance(entry, tuple)
            and len(entry) == 2
            and isinstance(entry[0], str)
            and (entry[1] is None or isinstance(entry[1], dict))
            for entry in mask
        ):
            keep_tree = dict(mask)
        else:
            keep_tree = self._mask_tree(mask)
        for k, v in items:
            if k not in keep_tree:
                continue
            keep_nested = keep_tree[k]
            if keep_nested is None:
                yield k, v
            elif isinstance(v, dict):
                yield k, dict(self.nested_filter(v.items(), keep_nested.items()))

    def preprocess_cell(self, cell, resources, cell_index):
        """
        All the code cells are returned with an empty metadata field.
        """
        if self.clear_cell_metadata and cell.cell_type == "code":  # noqa: SIM102
            # Remove metadata
            if "metadata" in cell:
                cell.metadata = dict(
                    self.nested_filter(cell.metadata.items(), self.preserve_cell_metadata_mask)
                )
        return cell, resources

    def preprocess(self, nb, resources):
        """
        Preprocessing to apply on each notebook.

        Must return modified nb, resources.

        Parameters
        ----------
        nb : NotebookNode
            Notebook being converted
        resources : dictionary
            Additional resources used in the conversion process.  Allows
            preprocessors to pass variables into the Jinja engine.
        """
        nb, resources = super().preprocess(nb, resources)
        if self.clear_notebook_metadata and "metadata" in nb:
            nb.metadata = dict(
                self.nested_filter(nb.metadata.items(), self.preserve_nb_metadata_mask)
            )
        return nb, resources
