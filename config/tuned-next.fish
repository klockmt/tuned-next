# One command per power mode.
function ultra-saver --description 'Power mode: most economical'
    sudo tuned-adm profile Ultra-Saver
end

function balanced --description 'Power mode: everyday use'
    sudo tuned-adm profile Balanced
end

function gaming --description 'Power mode: low latency for games'
    sudo tuned-adm profile Gaming-mode
end

function kernel-comp --description 'Power mode: maximum throughput for compiling'
    sudo tuned-adm profile Kernel-comp
end
