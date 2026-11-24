import React, { useState, useMemo } from 'react';

export function DataTable({
  columns,
  data,
  searchKey = '',
  onRowClick,
  emptyMessage = 'No data available',
  pageSize = 10,
  sortColumn,
  sortDirection,
  onSort,
  loading = false,
  totalItems,
  currentPage,
  onPageChange,
}) {
  const [localSearch, setLocalSearch] = useState(searchKey);
  const [localSort, setLocalSort] = useState({ column: sortColumn, direction: sortDirection });
  const [localPage, setLocalPage] = useState(currentPage);

  // Filter data
  const filteredData = useMemo(() => {
    if (!localSearch) return data;
    const term = localSearch.toLowerCase();
    return data.filter((row) =>
      columns.some((col) => {
        const value = row[col.key];
        return value?.toString().toLowerCase().includes(term);
      })
    );
  }, [data, localSearch, columns]);

  // Sort data
  const sortedData = useMemo(() => {
    if (!localSort.column) return filteredData;
    return [...filteredData].sort((a, b) => {
      const aVal = a[localSort.column];
      const bVal = b[localSort.column];
      if (aVal === bVal) return 0;
      const direction = localSort.direction === 'asc' ? 1 : -1;
      return aVal > bVal ? direction : -direction;
    });
  }, [filteredData, localSort]);

  // Paginate
  const paginatedData = useMemo(() => {
    if (!pageSize || totalItems === undefined) return sortedData;
    const start = (localPage - 1) * pageSize;
    return sortedData.slice(start, start + pageSize);
  }, [sortedData, pageSize, localPage, totalItems]);

  const handleSort = (column) => {
    if (!onSort) return;
    if (localSort.column === column) {
      onSort(column, localSort.direction === 'asc' ? 'desc' : 'asc');
    } else {
      onSort(column, 'asc');
    }
  };

  const handleSearch = (e) => {
    setLocalSearch(e.target.value);
    setLocalPage(1);
  };

  const handlePageChange = (page) => {
    setLocalPage(page);
    onPageChange?.(page);
  };

  const totalPages = pageSize && totalItems ? Math.ceil(totalItems / pageSize) : 1;

  return (
    <div className="data-table-container">
      {/* Search */}
      {columns.length > 0 && (
        <div className="table-search">
          <label htmlFor="table-search" className="visually-hidden">Search table</label>
          <input
            id="table-search"
            type="search"
            placeholder="Search..."
            value={localSearch}
            onChange={handleSearch}
            className="search-input"
            aria-label="Search table data"
          />
        </div>
      )}

      {/* Table */}
      <div className="table-wrapper" role="region" aria-label="Data table" tabIndex={0}>
        {loading ? (
          <div className="table-loading">
            <div className="loader-spinner" />
            <span>Loading...</span>
          </div>
        ) : data.length === 0 ? (
          <div className="table-empty">
            <span className="empty-icon" aria-hidden="true">📋</span>
            <p>{emptyMessage}</p>
          </div>
        ) : (
          <table className="data-table">
            <thead>
              <tr>
                {columns.map((col) => (
                  <th
                    key={col.key}
                    scope="col"
                    className={onSort && col.sortable ? 'sortable' : ''}
                    onClick={() => col.sortable && handleSort(col.key)}
                    style={{ width: col.width }}
                  >
                    <div className="th-content">
                      <span>{col.label}</span>
                      {onSort && col.sortable && localSort.column === col.key && (
                        <span className="sort-icon" aria-hidden="true">
                          {localSort.direction === 'asc' ? '↑' : '↓'}
                        </span>
                      )}
                    </div>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {paginatedData.map((row, index) => (
                <tr
                  key={row.id || index}
                  className={onRowClick ? 'clickable' : ''}
                  onClick={() => onRowClick?.(row)}
                >
                  {columns.map((col) => (
                    <td key={col.key}>
                      {col.render ? col.render(row[col.key], row) : row[col.key]}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        )}

        {/* Pagination */}
        {totalItems !== undefined && totalItems > pageSize && (
          <div className="table-pagination" role="navigation" aria-label="Pagination">
            <div className="pagination-info">
              Showing {(localPage - 1) * pageSize + 1} to{' '}
              {Math.min(localPage * pageSize, totalItems)} of {totalItems} results
            </div>
            <div className="pagination-controls">
              <button
                className="page-btn"
                onClick={() => handlePageChange(localPage - 1)}
                disabled={localPage <= 1}
                aria-label="Previous page"
              >
                ← Prev
              </button>
              <span className="page-indicator" aria-current="page">
                Page {localPage} of {totalPages}
              </span>
              <button
                className="page-btn"
                onClick={() => handlePageChange(localPage + 1)}
                disabled={localPage >= totalPages}
                aria-label="Next page"
              >
                Next →
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export default DataTable;